from guard.decision import decide
from guard.detectors import detect
from guard.pipeline import guard

CARD = "4111 1111 1111 1111"
AADHAAR = "2345 6789 0124"


def test_card_span_and_fields():
    text = f"my card number is {CARD}"
    (f,) = detect(text)
    assert text[f["start"]:f["end"]] == CARD
    assert f["type"] == "card" and f["checksum_ok"] is True and f["cue"] == "card"
    assert 0 < f["confidence"] <= 1


def test_no_context_lookalike_is_ignored():
    assert detect("my order id is 1234567890123456") == []


def test_offsets_with_devanagari_digits():
    text = "mera आधार नंबर ३१४१ ५९२६ ५३५१ hai"
    (f,) = detect(text)
    assert text[f["start"]:f["end"]] == "३१४१ ५९२६ ५३५१"


def test_offsets_with_zero_width_chars():
    text = "aadhaar 2345\u200b 6789 0124 ok"
    (f,) = detect(text)
    assert "ok" not in text[f["start"]:f["end"]] and text[f["end"] - 4:f["end"]] == "0124"


def test_offsets_with_fullwidth_digits():
    text = "pan ＡＢＣＰＥ１２３４Ｆ please"
    (f,) = detect(text)
    assert text[f["start"]:f["end"]] == "ＡＢＣＰＥ１２３４Ｆ"


def test_decide():
    assert decide([])[0] == "allow"
    assert decide(detect(f"aadhaar {AADHAAR}"))[0] == "mask"


def test_pipeline_masks_and_never_logs_raw(tmp_path):
    out = guard("s1", f"my card number is {CARD} and aadhaar {AADHAAR}")
    assert out["action"] == "mask"
    assert out["masked"] == "my card number is <CARD_1> and aadhaar <AADHAAR_1>"
    logged = (tmp_path / "decisions.jsonl").read_text()
    assert "4111" not in logged and "2345" not in logged


def test_pipeline_allows_benign():
    out = guard("s1", "hello, what is the FD rate?")
    assert out["action"] == "allow" and out["masked"] == "hello, what is the FD rate?"
