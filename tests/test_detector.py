from guard.detectors import detect
from guard.detectors.engine import check_input


def test_adapter_preserves_original_offsets():
    text = "PAN: ABCPE1234F"
    finding = detect(text)[0]
    assert text[finding["start"]:finding["end"]] == "ABCPE1234F"


def test_hinglish_cue_configuration_is_loaded():
    result = check_input("Mera Aadhaar number 234567890124 hai")
    assert result["action"] == "mask"
