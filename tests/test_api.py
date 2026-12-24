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


def test_validation_error_never_echoes_input():
    r = client.post("/guard", json={"session_id": "", "text": "2345 6789 0124"})
    assert r.status_code == 422 and r.json() == {"detail": "invalid request"} and "2345" not in r.text
    r = client.post("/guard", json={"session_id": "s", "text": 4111111111111111})
    assert r.status_code == 422 and "4111" not in r.text


def test_request_limits():
    ok = client.post("/guard", json={"session_id": "s" * 64, "text": "x" * 2000})
    assert ok.status_code == 200
    assert client.post("/guard", json={"session_id": "s", "text": "x" * 2001}).status_code == 422
    assert client.post("/guard", json={"session_id": "s" * 65, "text": "x"}).status_code == 422
    assert client.post("/guard", json={"session_id": "s", "text": ""}).status_code == 422


def test_history_masked_is_returned():
    client.post("/guard", json={"session_id": "h1", "text": "my card is 4111 1111"})
    body = client.post("/guard", json={"session_id": "h1", "text": "1111 1111"}).json()
    assert body["history_masked"] == ["my card is <CARD_1_PART>", "<CARD_1>"]
    assert "4111" not in str(body["history_masked"])
