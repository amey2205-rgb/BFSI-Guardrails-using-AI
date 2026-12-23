import json

from guard import pipeline, session

FINDING = {"type": "card", "start": 11, "end": 27, "checksum_ok": True, "cue": "card", "confidence": 1.0}
TEXT = "my card is 4111111111111111"


def test_allow_keeps_text(tmp_path):
    out = pipeline.guard("s1", "hello")
    assert out["action"] == "allow" and out["masked"] == "hello"
    assert len(out["rule_version"]) == 12 and out["latency_ms"] >= 0


def test_mask_replaces_and_logs(monkeypatch, tmp_path):
    monkeypatch.setattr(session, "detect", lambda text: [{**FINDING, "start": 11, "end": 27}])
    monkeypatch.setattr(pipeline, "decide", lambda findings: ("mask", "test"))
    out = pipeline.guard("s1", TEXT)
    assert out["masked"] == "my card is <CARD_1>"
    logged = (tmp_path / "decisions.jsonl").read_text()
    assert "4111" not in logged and json.loads(logged)["action"] == "mask"


def test_escalate_masks_credential(monkeypatch):
    monkeypatch.setattr(session, "detect", lambda text: [{**FINDING, "type": "credential", "start": 10, "end": 16}])
    monkeypatch.setattr(pipeline, "decide", lambda findings: ("escalate", "otp"))
    assert pipeline.guard("s1", "my otp is 482913")["masked"] == "my otp is <CREDENTIAL_1>"
