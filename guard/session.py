import hashlib
import hmac
import os
import re
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass, field

from guard.detectors import detect
from guard.detectors.normalise import normalise_digits
from guard.models import Finding

_RUN = re.compile(r"[0-9](?:[0-9 \-]*[0-9])?")
_CUE_CHARS = 40
_MAX_JOINED_DIGITS = 24


@dataclass
class Fragment:
    digits: str
    raw: str
    cue: str
    turn: int
    ts: float


@dataclass
class _Join:
    fragments: list[Fragment]
    value: str
    ftype: str
    span: tuple[int, int]


@dataclass
class _Session:
    salt: bytes = field(default_factory=lambda: os.urandom(16))
    fragments: list[Fragment] = field(default_factory=list)
    history: list[tuple[int, str]] = field(default_factory=list)
    names: dict[tuple[str, str], int] = field(default_factory=dict)
    counts: dict[str, int] = field(default_factory=dict)
    turn: int = 0
    last_seen: float = 0.0
    join: _Join | None = None
    tail: tuple[int, int, str] | None = None


def _runs(text: str) -> list[tuple[int, int, str]]:
    out = []
    for m in _RUN.finditer(normalise_digits(text)):
        digits = re.sub(r"\D", "", m.group())
        if len(digits) >= 2:
            out.append((m.start(), m.end(), digits))
    return out


class SessionBuffer:
    def __init__(self, max_fragments: int = 5, ttl_seconds: float = 120, idle_seconds: float = 1800,
                 max_sessions: int = 10000, clock: Callable[[], float] = time.monotonic) -> None:
        self.max_fragments = max_fragments
        self.ttl = ttl_seconds
        self.idle = idle_seconds
        self.max_sessions = max_sessions
        self.clock = clock
        self.lock = threading.RLock()
        self._sessions: OrderedDict[str, _Session] = OrderedDict()

    def reset(self) -> None:
        with self.lock:
            self._sessions.clear()

    def clear(self, session_id: str) -> None:
        with self.lock:
            self._sessions.pop(session_id, None)

    def history(self, session_id: str) -> list[str]:
        with self.lock:
            st = self._sessions.get(session_id)
            return [t for _, t in st.history] if st else []

    def _state(self, session_id: str) -> _Session:
        now = self.clock()
        for sid in [s for s, v in self._sessions.items() if now - v.last_seen > self.idle]:
            del self._sessions[sid]
        st = self._sessions.setdefault(session_id, _Session())
        self._sessions.move_to_end(session_id)
        while len(self._sessions) > self.max_sessions:
            self._sessions.popitem(last=False)
        st.last_seen = now
        st.fragments = [f for f in st.fragments if now - f.ts <= self.ttl]
        return st

    def placeholder(self, session_id: str, ftype: str, value: str, part: bool = False) -> str:
        with self.lock:
            st = self._state(session_id)
            norm = re.sub(r"[^0-9A-Z]", "", value.upper())
            key = (ftype, hmac.new(st.salt, norm.encode(), hashlib.sha256).hexdigest())
            if key not in st.names:
                st.counts[ftype] = st.counts.get(ftype, 0) + 1
                st.names[key] = st.counts[ftype]
            return f"<{ftype.upper()}_{st.names[key]}{'_PART' if part else ''}>"

    def namer(self, session_id: str, text: str) -> Callable[[Finding], str]:
        def name(f: Finding) -> str:
            st = self._sessions.get(session_id)
            if st and st.join and st.join.span == (f["start"], f["end"]) and st.join.ftype == f["type"]:
                value = st.join.value
            else:
                value = text[f["start"]:f["end"]]
            return self.placeholder(session_id, f["type"], value)
        return name

    def add(self, session_id: str, text: str) -> list[Finding]:
        with self.lock:
            st = self._state(session_id)
            st.join, st.tail = None, None
            findings = detect(text)
            runs = _runs(text)
            if runs:
                s, e, digits = runs[-1]
                st.tail = (s, e, digits)
                head_s, head_e, head_d = runs[0]
                covered = any(f["start"] < head_e and f["end"] > head_s for f in findings)
                if st.fragments and not covered:
                    joined = self._try_join(st, head_s, head_e, head_d)
                    if joined:
                        findings = findings + joined
            return findings

    def _try_join(self, st: _Session, head_s: int, head_e: int, head_d: str) -> list[Finding]:
        for k in range(len(st.fragments), 0, -1):
            used = st.fragments[-k:]
            value = "".join(f.digits for f in used) + head_d
            if len(value) > _MAX_JOINED_DIGITS:
                continue
            prefix = used[0].cue
            start = len(prefix)
            for f in detect(prefix + value):
                if f["start"] <= start and f["end"] >= start + len(value):
                    st.join = _Join(used, value, f["type"], (head_s, head_e))
                    return [{**f, "start": head_s, "end": head_e}]
        return []

    def commit(self, session_id: str, text: str, masked: str, action: str, findings: list[Finding]) -> None:
        with self.lock:
            st = self._state(session_id)
            st.turn += 1
            join, tail = st.join, st.tail
            st.join, st.tail = None, None
            consumed = False
            if join and action in ("mask", "escalate"):
                part = self.placeholder(session_id, join.ftype, join.value, part=True)
                for frag in join.fragments:
                    st.history = [(t, m[::-1].replace(frag.raw[::-1], part[::-1], 1)[::-1] if t == frag.turn else m)
                                  for t, m in st.history]
                st.fragments = [f for f in st.fragments if f not in join.fragments]
                consumed = True
            st.history.append((st.turn, masked))
            del st.history[:-self.max_fragments]
            if tail and not consumed:
                s, e, digits = tail
                if not any(f["start"] < e and f["end"] > s for f in findings):
                    st.fragments.append(Fragment(digits, text[s:e], text[max(0, s - _CUE_CHARS):s], st.turn, self.clock()))
                    del st.fragments[:-self.max_fragments]
