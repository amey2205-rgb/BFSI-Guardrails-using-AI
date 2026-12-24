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


def test_no_predictable_default_key(monkeypatch):
    from guard import audit

    monkeypatch.delenv("GUARD_HMAC_KEY", raising=False)
    monkeypatch.delenv("GUARD_LOG_KEY", raising=False)
    monkeypatch.setattr(audit, "_fallback_key", None)
    first = audit.session_token("s")
    assert first == audit.session_token("s")
    monkeypatch.setattr(audit, "_fallback_key", None)
    assert audit.session_token("s") != first


def test_env_key_gives_stable_token(monkeypatch):
    from guard import audit

    monkeypatch.setenv("GUARD_HMAC_KEY", "k1")
    a = audit.session_token("s")
    monkeypatch.setenv("GUARD_HMAC_KEY", "k2")
    assert a != audit.session_token("s")
