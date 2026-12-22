import re

from guard import pipeline
from guard import session as session_module
from guard.detectors.checksums import luhn
from guard.session import SessionBuffer

CARD = "4111111111111111"
OTHER = "5555555555554444"


def fake_detect(text):
    return [{"type": "card", "start": m.start(), "end": m.end(), "checksum_ok": True, "cue": "card", "confidence": 1.0}
            for m in re.finditer(r"\d{16}", text) if luhn(m.group())]


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def run(buf, sid, text):
    findings = buf.add(sid, text)
    masked = text
    action = "mask" if findings else "allow"
    if findings:
        from guard.masking import mask_text
        masked = mask_text(text, findings, buf.namer(sid, text))
    buf.commit(sid, text, masked, action, findings)
    return findings, masked


def setup(monkeypatch):
    monkeypatch.setattr(session_module, "detect", fake_detect)
    clock = Clock()
    return SessionBuffer(clock=clock), clock


def test_split_two_turns(monkeypatch):
    buf, _ = setup(monkeypatch)
    f1, m1 = run(buf, "s", "my card is 4111 1111")
    assert f1 == [] and m1 == "my card is 4111 1111"
    f2, m2 = run(buf, "s", "1111 1111")
    assert len(f2) == 1 and (f2[0]["start"], f2[0]["end"]) == (0, 9)
    assert m2 == "<CARD_1>"
    assert buf.history("s") == ["my card is <CARD_1_PART>", "<CARD_1>"]


def test_split_four_turns(monkeypatch):
    buf, _ = setup(monkeypatch)
    for part in ("my card is 4111", "1111", "1111"):
        assert run(buf, "s", part)[0] == []
    f, m = run(buf, "s", "1111")
    assert len(f) == 1 and m == "<CARD_1>"
    assert buf.history("s")[0] == "my card is <CARD_1_PART>"


def test_ttl_expiry_blocks_join(monkeypatch):
    buf, clock = setup(monkeypatch)
    run(buf, "s", "my card is 4111 1111")
    clock.now += 121
    assert run(buf, "s", "1111 1111")[0] == []


def test_unrelated_numbers_not_joined(monkeypatch):
    buf, _ = setup(monkeypatch)
    run(buf, "s", "order 1234 5678")
    assert run(buf, "s", "ref 8765 4321")[0] == []


def test_sessions_are_isolated(monkeypatch):
    buf, _ = setup(monkeypatch)
    run(buf, "a", "my card is 4111 1111")
    assert run(buf, "b", "1111 1111")[0] == []


def test_fragments_cleared_after_mask(monkeypatch):
    buf, _ = setup(monkeypatch)
    run(buf, "s", "my card is 4111 1111")
    run(buf, "s", "1111 1111")
    assert buf._sessions["s"].fragments == []
    assert run(buf, "s", "1111 1111")[0] == []


def test_fragment_limit(monkeypatch):
    buf, _ = setup(monkeypatch)
    monkeypatch.setattr(session_module, "detect", lambda text: [])
    for i in range(8):
        run(buf, "s", f"note {i}1 {i}2")
    assert len(buf._sessions["s"].fragments) == 5


def test_consistent_placeholders(monkeypatch):
    buf, _ = setup(monkeypatch)
    assert run(buf, "s", f"card {CARD}")[1] == "card <CARD_1>"
    assert run(buf, "s", f"card {OTHER}")[1] == "card <CARD_2>"
    assert run(buf, "s", f"again {CARD}")[1] == "again <CARD_1>"


def test_expired_fragments_dropped_and_idle_session_removed(monkeypatch):
    buf, clock = setup(monkeypatch)
    run(buf, "s", "my card is 4111 1111")
    clock.now += 5000
    run(buf, "other", "hi")
    assert "s" not in buf._sessions


def test_pipeline_end_to_end(monkeypatch):
    monkeypatch.setattr(session_module, "detect", fake_detect)
    monkeypatch.setattr(pipeline, "decide", lambda f: ("mask" if f else "allow", "t"))
    assert pipeline.guard("e2e", "my card is 4111 1111")["action"] == "allow"
    out = pipeline.guard("e2e", "1111 1111")
    assert out["action"] == "mask" and out["masked"] == "<CARD_1>"
    assert pipeline.SESSIONS.history("e2e")[0] == "my card is <CARD_1_PART>"


def test_real_detector_card_split_across_turns():
    assert pipeline.guard("r1", "my card number is 4111 1111")["action"] == "allow"
    out = pipeline.guard("r1", "1111 1111")
    assert out["action"] == "mask" and out["masked"] == "<CARD_1>"
    assert pipeline.SESSIONS.history("r1")[0] == "my card number is <CARD_1_PART>"


def test_real_detector_aadhaar_split_across_turns():
    assert pipeline.guard("r2", "my aadhaar is 2345 6789")["action"] == "allow"
    assert pipeline.guard("r2", "0124")["action"] == "mask"


def test_real_detector_order_number_split_stays_allowed():
    pipeline.guard("r3", "order id 4111 1111")
    assert pipeline.guard("r3", "1111 1111")["action"] == "allow"


def test_real_detector_same_card_same_placeholder_across_turns():
    pipeline.guard("r4", "card 4111 1111 1111 1111")
    out = pipeline.guard("r4", "again 4111111111111111")
    assert out["masked"] == "again <CARD_1>"


def test_concurrent_guard_calls_do_not_error():
    from concurrent.futures import ThreadPoolExecutor

    def call(i):
        return pipeline.guard(f"t{i % 5}", "my card is 4111 1111 1111 1111" if i % 2 else "hello")["action"]

    with ThreadPoolExecutor(8) as ex:
        actions = list(ex.map(call, range(200)))
    assert set(actions) == {"allow", "mask"}
