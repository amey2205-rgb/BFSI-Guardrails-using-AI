import pytest

from guard.pipeline import SESSIONS


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    monkeypatch.setenv("GUARD_LOG", str(tmp_path / "decisions.jsonl"))
    SESSIONS.reset()
