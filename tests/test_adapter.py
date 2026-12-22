import re

from guard import pipeline
from guard.detectors import detect

CARD = "4111111111111111"


def test_offsets_point_into_original_text():
    text = f"my card is {CARD}"
    f = detect(text)[0]
    assert text[f["start"]:f["end"]] == CARD


def test_offsets_survive_zero_width_and_devanagari():
    text = "my card 4111\u200b 1111 1111\u200b 1111 ok"
    f = detect(text)[0]
    assert text[f["start"]:f["end"]] == "4111\u200b 1111 1111\u200b 1111"
    text = "आधार ३१४१ ५९२६ ५३५१ दे दो"
    f = detect(text)[0]
    assert text[f["start"]:f["end"]] == "३१४१ ५९२६ ५३५१"


def test_finding_shape_matches_contract():
    f = detect("aadhaar 2345 6789 0124")[0]
    assert set(f) == {"type", "start", "end", "checksum_ok", "cue", "confidence"}
    assert f["type"] == "aadhaar" and f["cue"] == "aadhaar" and 0 <= f["confidence"] <= 1


def test_guard_masks_card_with_placeholder():
    out = pipeline.guard("s1", f"my card number is {CARD[:4]} {CARD[4:8]} {CARD[8:12]} {CARD[12:]}")
    assert out["action"] == "mask" and out["masked"] == "my card number is <CARD_1>"


def test_guard_escalates_otp_without_echo():
    out = pipeline.guard("s1", "my otp is 482913")
    assert out["action"] == "escalate" and out["masked"] == "my otp is <CREDENTIAL_1>"


def test_guard_masks_after_zero_width_evasion():
    out = pipeline.guard("s1", "card 4111\u200b 1111 1111 1111 please")
    assert out["masked"] == "card <CARD_1> please"


def test_guard_allows_order_number_lookalike():
    assert pipeline.guard("s1", "order id 4111 1111 1111 1111")["action"] == "allow"


def test_rule_version_is_12_hex():
    assert re.fullmatch(r"[0-9a-f]{12}", pipeline.RULE_VERSION)
