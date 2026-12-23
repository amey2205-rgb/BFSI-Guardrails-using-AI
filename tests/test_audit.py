import json

from guard.audit import log_decision, session_token

RESULT = {"action": "mask", "masked": "x", "findings": [{"type": "card"}, {"type": "card"}, {"type": "pan"}],
          "rule_version": "abc123", "reason": "test", "latency_ms": 1.5}


def test_log_has_no_raw_session_or_text(tmp_path):
    log_decision("session-secret", RESULT)
    line = (tmp_path / "decisions.jsonl").read_text().strip()
    record = json.loads(line)
    assert record["types"] == ["card", "pan"] and record["count"] == 3
    assert "session-secret" not in line and "masked" not in record
    assert record["session"] == session_token("session-secret") and record["latency_ms"] == 1.5


def test_log_failure_never_raises(tmp_path, monkeypatch):
    monkeypatch.setenv("GUARD_LOG", str(tmp_path))
    log_decision("s", RESULT)
