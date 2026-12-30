"""
guard/detectors/rules.py - deterministic identifier rules for the BFSI guardrail (Member 1).

Pipeline per the PDF: normalise -> regex candidate -> checksum -> context cue.
Deterministic; checksums come from guard.detectors.checksums, cue lists from guard/cues.yaml.

Public API
    luhn_valid(digits)            -> bool   (payment cards)
    verhoeff_valid(digits)        -> bool   (Aadhaar checksum)
    verhoeff_check_digit(digits)  -> str    (used by tests to build valid numbers)
    pan_valid(pan)                -> bool   (structure check)
    aadhaar_valid(number)         -> bool   (12 digits, first digit 2-9, Verhoeff)
    find_sensitive(text)          -> list[dict]
    check_input(text)             -> {action, masked, text, findings, rule_version, reason}
                                     action: allow | mask | escalate (credential found)

Use SYNTHETIC data only. Never put real Aadhaar / PAN / card numbers in tests or logs.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from pathlib import Path

import yaml

from guard.detectors.checksums import luhn, verhoeff
from guard.detectors.checksums import verhoeff_check_digit as _check_digit

# ---------------------------------------------------------------- normalisation
_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"), None)


def normalise(text: str) -> str:
    """NFKC (full-width digits -> ASCII), drop zero-width chars, map Devanagari digits.
    Not length-preserving: offsets refer to the normalised text (see guard.detectors)."""
    text = unicodedata.normalize("NFKC", text).translate(_ZERO_WIDTH)
    out = []
    for ch in text:
        if "\u0966" <= ch <= "\u096f":          # Devanagari digits ०-९
            out.append(str(ord(ch) - 0x0966))
        else:
            out.append(ch)
    return "".join(out)


# ------------------------------------------------------------------ checksums
def luhn_valid(digits: str) -> bool:
    """Luhn mod-10 check, 13-19 digits (card length range)."""
    return 13 <= len(digits) <= 19 and luhn(digits)


def verhoeff_valid(digits: str) -> bool:
    return verhoeff(digits)


def verhoeff_check_digit(digits: str) -> str:
    return _check_digit(digits)


# ----------------------------------------------------------------- Aadhaar/PAN
def aadhaar_valid(number: str) -> bool:
    """12 digits, first digit 2-9 (UIDAI never issues 0/1), Verhoeff checksum OK."""
    n = re.sub(r"[ -]", "", number)
    return len(n) == 12 and n.isdigit() and n[0] in "23456789" and verhoeff_valid(n)


# 4th char = holder type: P person, C company, H HUF, F firm, A AOP, T trust,
# B BOI, L local authority, J artificial juridical person, G government (Income Tax Dept list)
_PAN_HOLDER_TYPES = set("PCHFATBLJG")
_PAN_STRUCT = re.compile(r"^[A-Z]{5}[0-9]{4}[A-Z]$")


def pan_valid(pan: str) -> bool:
    pan = pan.strip().upper()
    return bool(_PAN_STRUCT.match(pan)) and pan[3] in _PAN_HOLDER_TYPES


# --------------------------------------------------------------- candidates
_CARD_RE = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
_AADHAAR_RE = re.compile(r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)")
_PAN_RE = re.compile(r"(?<![A-Za-z0-9])(?:[A-Za-z][ -]?){5}(?:\d[ -]?){4}[A-Za-z](?![A-Za-z0-9])")
_CRED_SKIP_RE = re.compile(r"expire|valid|within|minute|second|digit|length|resend", re.IGNORECASE)
CUES_PATH = Path(__file__).resolve().parent.parent / "cues.yaml"


def _cue_re(words: list[str]) -> re.Pattern:
    ascii_words = [re.escape(w) for w in words if w.isascii()]
    other = [re.escape(w) for w in words if not w.isascii()]
    parts = ([r"\b(?:" + "|".join(ascii_words) + r")\b"] if ascii_words else []) + other
    return re.compile("|".join(parts), re.IGNORECASE)


def _cred_re(words: list[str]) -> re.Pattern:
    ascii_words = [re.escape(w) for w in words if w.isascii()]
    other = [re.escape(w) for w in words if not w.isascii()]
    keyword = ([r"\b(?:" + "|".join(ascii_words) + r")\b(?!\s*-?\s*code)"] if ascii_words else []) + other
    return re.compile(
        "(?:" + "|".join(keyword) + r")(?P<gap>[^\d\n]{0,25}?)(?<!\d)(?P<val>\d{3,6})(?!\d)",
        re.IGNORECASE,
    )


def _cred_after_re(words: list[str]) -> re.Pattern:
    """Match a short numeric code followed by a credential cue later in the message."""
    ascii_words = [re.escape(w) for w in words if w.isascii()]
    other = [re.escape(w) for w in words if not w.isascii()]
    keyword = ([r"\\b(?:" + "|".join(ascii_words) + r")\\b"] if ascii_words else []) + other
    return re.compile(
        r"(?<!\\d)(?P<val>\\d{3,6})(?!\\d)(?P<gap>[^\\d\\n]{0,80}?)(?P<keyword>(?:"
        + "|".join(keyword) + r"))",
        re.IGNORECASE,
    )


_CARD_LAST4_RE = re.compile(
    r"\\b(?:credit\\s+card|debit\\s+card|card)\\b[^\\n.!?]{0,30}?"
    r"\\b(?:ends?|ending|last\\s+(?:four|4))\\b[^\\n.!?]{0,12}\\d{4}\\b",
    re.IGNORECASE,
)


def load_cues(path: Path | str = CUES_PATH) -> None:
    """(Re)load the cue lists from YAML; called once at import and by tests."""
    global _CUES, _NEGATIVE, _CRED_RE, _CRED_AFTER_RE, _WINDOW_BEFORE, _WINDOW_AFTER
    with open(path, encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    _CUES = {kind: _cue_re(cfg["positive"][kind]) for kind in ("card", "aadhaar", "pan")}
    _NEGATIVE = _cue_re(cfg["negative"])
    _CRED_RE = _cred_re(cfg["credential"])
    _CRED_AFTER_RE = _cred_after_re(cfg["credential"])
    _WINDOW_BEFORE = int(cfg.get("window_chars", 40))
    _WINDOW_AFTER = int(cfg.get("window_after_chars", 15))


load_cues()


def _nearest(rx: re.Pattern, text: str, start: int, end: int) -> tuple[int, str] | None:
    """Closest cue to the candidate as (distance, cue); None if no cue in the window."""
    best = None
    for m in rx.finditer(text, max(0, start - _WINDOW_BEFORE), start):
        best = min(best or (start, ""), (start - m.end(), m.group().lower()))
    for m in rx.finditer(text, end, end + _WINDOW_AFTER):
        best = min(best or (end + _WINDOW_AFTER, ""), (m.start() - end, m.group().lower()))
    return best


def _mask_keep_last(value: str, keep: int) -> str:
    """Replace letters/digits with X but keep the last `keep` alphanumerics and separators."""
    alnum_total = sum(ch.isalnum() for ch in value)
    seen, out = 0, []
    for ch in value:
        if ch.isalnum():
            seen += 1
            out.append(ch if seen > alnum_total - keep else "X")
        else:
            out.append(ch)
    return "".join(out)


# ------------------------------------------------------------------ detection
def find_sensitive(text: str) -> list[dict]:
    """Findings sorted by position; they never hold the raw value.

    Policy (docs/contract.md):
      checksum / PAN structure invalid          -> ignore
      valid, nearest cue is negative (order/ref) -> ignore
      valid, positive cue nearby                 -> flag "high"
      valid, no cue                              -> flag "high" (card, PAN) or "low" (Aadhaar)
      OTP/CVV/PIN keyword followed by digits     -> "credential" finding
    """
    text = normalise(text)
    findings: list[dict] = []
    taken: list[tuple[int, int]] = []

    def overlaps(s: int, e: int) -> bool:
        return any(s < te and e > ts for ts, te in taken)

    def add(kind, m, valid, keep):
        if not valid or overlaps(m.start(), m.end()):
            return
        pos = _nearest(_CUES[kind], text, m.start(), m.end())
        neg = _nearest(_NEGATIVE, text, m.start(), m.end())
        if neg and (not pos or neg[0] < pos[0]):
            return
        findings.append({
            "type": kind, "start": m.start(), "end": m.end(),
            "checksum_ok": None if kind == "pan" else True,
            "context": bool(pos), "cue": pos[1] if pos else None,
            "confidence": "high" if pos or kind != "aadhaar" else "low",
            "preview": _mask_keep_last(m.group(), keep),
        })
        taken.append((m.start(), m.end()))

    for m in _CARD_RE.finditer(text):
        add("card", m, luhn_valid(re.sub(r"\D", "", m.group())), 4)
    for m in _AADHAAR_RE.finditer(text):
        add("aadhaar", m, aadhaar_valid(m.group()), 4)
    for m in _PAN_RE.finditer(text):
        add("pan", m, pan_valid(re.sub(r"[ -]", "", m.group())), 4)

    for m in _CRED_RE.finditer(text):
        s, e = m.start("val"), m.end("val")
        if _CRED_SKIP_RE.search(m.group("gap")) or overlaps(s, e):
            continue
        findings.append({
            "type": "credential", "start": s, "end": e, "checksum_ok": None,
            "context": True, "cue": m.group().split()[0].lower(), "confidence": "high",
            "preview": "X" * (e - s),
        })
        taken.append((s, e))

    # Some users identify a code only after disclosing its digits, e.g.
    # "The code I got is 963994 ... It is the OTP." Look backwards for a
    # code-related context, or accept a direct "is/was the OTP" construction.
    for m in _CRED_AFTER_RE.finditer(text):
        s, e = m.start("val"), m.end("val")
        if overlaps(s, e) or _CRED_SKIP_RE.search(m.group("gap")):
            continue
        # A card's last four digits are not a PIN. This explicit guard also
        # prevents a later, unrelated credential cue from reclassifying them.
        card_context = text[max(0, s - 45):e]
        if _CARD_LAST4_RE.search(card_context):
            continue
        before = text[max(0, s - 80):s]
        has_code_context = bool(re.search(
            r"\\b(?:code|verification|passcode|one[- ]time|security code|login code|authentication code)\\b",
            before, re.IGNORECASE,
        ))
        direct_credential_statement = bool(re.search(
            r"\\b(?:is|was)\\s+(?:the\\s+)?$",
            m.group("gap"), re.IGNORECASE,
        ))
        if not (has_code_context or direct_credential_statement):
            continue
        findings.append({
            "type": "credential", "start": s, "end": e, "checksum_ok": None,
            "context": True, "cue": m.group("keyword").lower(), "confidence": "high",
            "preview": "X" * (e - s),
        })
        taken.append((s, e))

    return sorted(findings, key=lambda f: f["start"])


def mask_text(text: str, findings: list[dict]) -> str:
    out = text
    for f in sorted(findings, key=lambda f: f["start"], reverse=True):
        out = out[: f["start"]] + f["preview"] + out[f["end"]:]
    return out


# ------------------------------------------------------------- rule version
def rule_version() -> str:
    """12-hex SHA-256 of this file: any rule change gives a new version (for replay)."""
    data = b"".join(f.read_bytes().replace(b"\r\n", b"\n") for f in (Path(__file__), CUES_PATH))
    return hashlib.sha256(data).hexdigest()[:12]


# ----------------------------------------------------------------- interface
def check_input(text: str) -> dict:
    """Agreed interface: returns {action, masked, text, ...}.
    `masked` / `text` = the text that is safe to forward to the LLM."""
    norm = normalise(text)
    findings = find_sensitive(norm)
    masked = mask_text(norm, findings)
    kinds = sorted({f["type"] for f in findings})
    action = "escalate" if "credential" in kinds else "mask" if findings else "allow"
    return {
        "action": action,
        "masked": masked,
        "text": masked,
        "findings": findings,
        "rule_version": rule_version(),
        "reason": ("Sensitive identifier(s) detected: " + ", ".join(kinds))
                  if findings else "No sensitive candidate detected",
    }


if __name__ == "__main__":  # python -m guard.detectors.rules "text"
    import json
    import sys
    print(json.dumps(check_input(" ".join(sys.argv[1:]) or "hello"), indent=2))
