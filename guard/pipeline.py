import hashlib
import time
from pathlib import Path

from guard.audit import log_decision
from guard.decision import decide
from guard.masking import mask_text
from guard.session import SessionBuffer

_FILES = (Path(__file__).with_name("cues.yaml"), Path(__file__).with_name("detectors") / "engine.py")
SESSIONS = SessionBuffer()
RULE_VERSION = hashlib.sha256(b"".join(f.read_bytes().replace(b"\r\n", b"\n") for f in _FILES)).hexdigest()[:12]


def guard(session_id: str, text: str) -> dict:
    t0 = time.perf_counter()
    with SESSIONS.lock:
        findings = SESSIONS.add(session_id, text)
        action, reason = decide(findings)
        masked = text
        if action in ("mask", "escalate"):
            masked = mask_text(text, findings, SESSIONS.namer(session_id, text))
        SESSIONS.commit(session_id, text, masked, action, findings)
        history = SESSIONS.history(session_id)
    result = {"action": action, "masked": masked, "findings": findings,
              "rule_version": RULE_VERSION, "reason": reason, "history_masked": history,
              "latency_ms": round((time.perf_counter() - t0) * 1000, 3)}
    log_decision(session_id, result)
    return result


def fail_closed() -> dict:
    return {"action": "escalate", "masked": "", "findings": [], "rule_version": RULE_VERSION,
            "reason": "Internal error; failing closed", "history_masked": []}
