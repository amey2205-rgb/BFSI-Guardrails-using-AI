from guard.masking import mask_text


def f(type_, start, end):
    return {"type": type_, "start": start, "end": end, "checksum_ok": True, "cue": None, "confidence": 1.0}


def test_no_findings_returns_text():
    assert mask_text("hello", []) == "hello"


def test_single_finding():
    text = "my aadhaar is 234567890124 ok"
    assert mask_text(text, [f("aadhaar", 14, 26)]) == "my aadhaar is <AADHAAR_1> ok"


def test_numbering_per_type_and_order():
    text = "a 1111 b 2222 c 3333"
    out = mask_text(text, [f("card", 16, 20), f("card", 2, 6), f("pan", 9, 13)])
    assert out == "a <CARD_1> b <PAN_1> c <CARD_2>"


def test_overlap_and_bad_offsets_skipped():
    text = "abcdefghij"
    out = mask_text(text, [f("card", 0, 5), f("pan", 3, 8), f("pan", 6, 6), f("pan", 8, 99)])
    assert out == "<CARD_1>fghij"


def test_custom_namer():
    assert mask_text("a 1111 b", [f("card", 2, 6)], lambda x: "<X>") == "a <X> b"
