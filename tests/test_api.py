from fastapi.testclient import TestClient

import api.main
from api.main import app

client = TestClient(app)


def test_health():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_guard_stub():
    response = client.post(
        "/guard",
        json={"session_id": "test-001", "text": "How do I update PAN details?"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["action"] == "allow"
    assert body["findings"] == []
    assert len(body["rule_version"]) == 12


def test_guard_fails_closed(monkeypatch):
    def boom(session_id, text):
        raise RuntimeError("boom")

    monkeypatch.setattr(api.main, "guard", boom)
    response = client.post("/guard", json={"session_id": "s", "text": "hi"})
    assert response.status_code == 200
    assert response.json()["action"] == "escalate"
    assert response.json()["masked"] == ""


def test_guard_rejects_bad_request():
    assert client.post("/guard", json={"text": "x"}).status_code == 422


def test_failure_is_logged_without_message_text(monkeypatch, caplog):
    def boom(session_id, text):
        raise ValueError(f"bad input {text}")

    monkeypatch.setattr(api.main, "guard", boom)
    client.post("/guard", json={"session_id": "s", "text": "4111111111111111"})
    assert "ValueError" in caplog.text and "4111111111111111" not in caplog.text
