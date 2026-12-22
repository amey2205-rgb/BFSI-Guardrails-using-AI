import hashlib
from pathlib import Path

from guard.audit import log_decision
from guard.decision import decide
from guard.detectors import detect
from guard.masking import mask_text

_FILES = (Path(__file__).with_name("cues.yaml"), Path(__file__).parent.parent / "rules.py")
RULE_VERSION = hashlib.sha256(b"".join(f.read_bytes() for f in _FILES)).hexdigest()[:12]


def guard(session_id: str, text: str) -> dict:
    findings = detect(text)
    action, reason = decide(findings)
    masked = mask_text(text, findings) if action in ("mask", "escalate") else text
    result = {"action": action, "masked": masked, "findings": findings,
              "rule_version": RULE_VERSION, "reason": reason}
    log_decision(session_id, result)
    return result


def fail_closed() -> dict:
    return {"action": "escalate", "masked": "", "findings": [], "rule_version": RULE_VERSION,
            "reason": "Internal error; failing closed"}
