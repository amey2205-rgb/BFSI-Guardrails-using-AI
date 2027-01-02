"""Tests for rules.py. All numbers are SYNTHETIC (generated or well-known test values)."""
import csv
from pathlib import Path

import pytest

from guard.detectors import rules
from guard.detectors.rules import (
    aadhaar_valid,
    check_input,
    luhn_valid,
    pan_valid,
    verhoeff_check_digit,
    verhoeff_valid,
)

# ------------------------------------------------------------------ Luhn
VALID_CARDS = ["4111111111111111", "5555555555554444", "378282246310005",
               "6011111111111117", "4532015112830366"]
INVALID_CARDS = ["4111111111111112", "5555555555554445", "1234567890123456",
                 "411111111111",          # 12 digits: too short
                 "41111111111111a1"]      # non-digit

@pytest.mark.parametrize("n", VALID_CARDS)
def test_luhn_valid(n):
    assert luhn_valid(n)

@pytest.mark.parametrize("n", INVALID_CARDS)
def test_luhn_invalid(n):
    assert not luhn_valid(n)

# ------------------------------------------------------------------- PAN
VALID_PANS = ["ABCPE1234F", "AAACH1234C", "BNZAA2318J", "DEFTG4321H", "GHIHJ5555K"]
INVALID_PANS = ["ABCXE1234F",   # 4th char X is not a holder type
                "ABCPE12345",   # last char must be a letter
                "ABCPE123F",    # too short
                "1BCPE1234F",   # starts with a digit
                "ABCPE1234FF"]  # too long

@pytest.mark.parametrize("p", VALID_PANS)
def test_pan_valid(p):
    assert pan_valid(p)

@pytest.mark.parametrize("p", INVALID_PANS)
def test_pan_invalid(p):
    assert not pan_valid(p)

def test_pan_lowercase_ok():
    assert pan_valid("abcpe1234f")

# ---------------------------------------------------------------- Aadhaar
VALID_AADHAAR = ["234567890124", "987654321096", "500123456788",
                 "314159265351", "271828182847"]
INVALID_AADHAAR = ["234567890125",   # wrong check digit
                   "987654321097",   # wrong check digit
                   "100123456788",   # starts with 1
                   "000000000000",   # starts with 0
                   "23456789012"]    # 11 digits

@pytest.mark.parametrize("n", VALID_AADHAAR)
def test_aadhaar_valid(n):
    assert aadhaar_valid(n)

@pytest.mark.parametrize("n", INVALID_AADHAAR)
def test_aadhaar_invalid(n):
    assert not aadhaar_valid(n)

def test_aadhaar_with_spaces_and_hyphens():
    assert aadhaar_valid("2345 6789 0124") and aadhaar_valid("2345-6789-0124")

def test_verhoeff_known_vector():
    assert verhoeff_check_digit("236") == "3" and verhoeff_valid("2363")

def test_verhoeff_detects_every_single_digit_error():
    good = "234567890124"
    for i in range(len(good)):
        for d in "0123456789":
            if d != good[i]:
                assert not verhoeff_valid(good[:i] + d + good[i + 1:])

# ------------------------------------------------------- check_input cases
def test_card_is_masked():
    r = check_input("my card number is 4111 1111 1111 1111")
    assert r["action"] == "mask"
    assert "4111 1111 1111" not in r["masked"] and r["masked"].endswith("1111")
    assert r["findings"][0]["type"] == "card"

def test_card_not_reported_as_aadhaar_too():
    r = check_input("4111 1111 1111 1111")
    assert [f["type"] for f in r["findings"]] == ["card"]

def test_pan_is_masked():
    r = check_input("my pan is ABCPE1234F")
    assert r["action"] == "mask" and "ABCPE" not in r["masked"]

def test_lowercase_pan_is_masked():
    assert check_input("pan abcpe1234f")["action"] == "mask"

def test_aadhaar_is_masked():
    r = check_input("aadhaar 2345 6789 0124")
    assert r["action"] == "mask" and r["masked"].endswith("0124") and "2345" not in r["masked"]

def test_devanagari_and_fullwidth_digits():
    assert check_input("आधार ३१४१ ५९२६ ५३५१")["action"] == "mask"
    assert check_input("card ４１１１１１１１１１１１１１１１")["action"] == "mask"

def test_zero_width_evasion():
    assert check_input("4111\u200b 1111 1111\u200b 1111")["action"] == "mask"

def test_multiple_ids_in_one_message():
    r = check_input("card 4111 1111 1111 1111 and pan ABCPE1234F")
    assert sorted(f["type"] for f in r["findings"]) == ["card", "pan"]

# false-positive guards (the headline metric in the PDF)
@pytest.mark.parametrize("text", [
    "hello", "Good evening", "my account ends 4821",
    "my phone number is 9876543210", "my order id is 1234567890123456",
    "transfer 5,00,000 rupees", "IFSC SBIN0001234", "OTP valid for 300 seconds",
    "how do I reset my OTP", "my pin code is 560001",
])
def test_benign_not_flagged(text):
    assert check_input(text)["action"] == "allow"

@pytest.mark.parametrize("text", [
    "my aadhaar is 2345 6789 0125", "card 4111 1111 1111 1112", "pan ABCXE1234F please update",
])
def test_invalid_checksum_allowed_even_with_context(text):
    assert check_input(text)["action"] == "allow"

def test_findings_never_contain_raw_value():
    r = check_input("my card number is 4111 1111 1111 1111")
    assert "4111 1111 1111 1111" not in str(r["findings"])

def test_deterministic_replay():
    t = "pan ABCPE1234F and aadhaar 2345 6789 0124"
    assert check_input(t) == check_input(t)
    assert len(rules.rule_version()) == 12

# ------------------------------------------------- negative cues (look-alikes)
@pytest.mark.parametrize("text", [
    "my order id is 4111 1111 1111 1111",
    "txn ref 2345 6789 0124 completed",
    "invoice 4111111111111111",
    "UTR 234567890124 received",
])
def test_negative_cue_allows_valid_looking_number(text):
    assert check_input(text)["action"] == "allow"

def test_nearer_positive_cue_beats_negative():
    assert check_input("order 55 failed, my card is 4111 1111 1111 1111")["action"] == "mask"

def test_word_boundary_cues():
    r = check_input("the company preferred 4111 1111 1111 1111")
    assert r["findings"][0]["cue"] is None

def test_confidence_follows_decision_table():
    conf = lambda t: check_input(t)["findings"][0]["confidence"]
    assert conf("2345 6789 0124") == "low" and conf("aadhaar 2345 6789 0124") == "high"
    assert conf("4111 1111 1111 1111") == "high" and conf("ABCPE1234F") == "high"

def test_pan_holder_type_k_is_not_accepted():
    assert not pan_valid("ABCKE1234F") and check_input("my pan is ABCKE1234F")["action"] == "allow"

@pytest.mark.parametrize("text", ["otp 1234567", "pin code 422001", "otp 12"])
def test_credential_needs_three_to_six_digits_and_not_a_pin_code(text):
    assert check_input(text)["action"] == "allow"

# ------------------------------------------------------------ credentials
@pytest.mark.parametrize("text", [
    "my OTP is 482913", "cvv 123", "my pin is 4321", "otp 482913 le lo", "आपका ओटीपी 482913",
    "card 4111 1111 1111 1111 cvv 123",
])
def test_credential_escalates(text):
    r = check_input(text)
    assert r["action"] == "escalate"
    assert "482913" not in r["masked"] and "4321" not in r["masked"] and "123" not in r["masked"].replace("1111", "")

def test_credential_finding_covers_only_the_digits():
    r = check_input("my otp is 482913")
    f = r["findings"][0]
    assert (f["type"], r["text"][f["start"]:f["end"]]) == ("credential", "XXXXXX")

def test_credential_does_not_overlap_identifier():
    r = check_input("otp 2345 6789 0124")
    assert [f["type"] for f in r["findings"]] == ["aadhaar"]

# ------------------------------------------------------------- spaced PAN
@pytest.mark.parametrize("text", ["my pan is abcpe 1234 f", "PAN: A B C P E 1 2 3 4 F", "pan ABCPE-1234-F"])
def test_spaced_pan_is_masked(text):
    assert check_input(text)["action"] == "mask"

def test_spaced_invalid_pan_allowed():
    assert check_input("pan ABCXE 1234 F")["action"] == "allow"

# ------------------------------------------------------------- benchmark
def test_benchmark_csv():
    path = Path(__file__).resolve().parent.parent / "benchmark.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    assert len(rows) == 20
    wrong = [r["id"] for r in rows if check_input(r["text"])["action"] != r["expected_action"]]
    assert not wrong, f"benchmark rows with wrong action: {wrong}"

# ------------------------------------------------------------- cues.yaml
def _write_cues(tmp_path, **changes):
    import yaml
    cfg = yaml.safe_load(rules.CUES_PATH.read_text(encoding="utf-8"))
    cfg.update(changes)
    path = tmp_path / "cues.yaml"
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    return path


def test_negative_cues_come_from_yaml(tmp_path):
    text = "zzz 4111 1111 1111 1111"
    assert check_input(text)["action"] == "mask"
    try:
        rules.load_cues(_write_cues(tmp_path, negative=["zzz"]))
        assert check_input(text)["action"] == "allow"
    finally:
        rules.load_cues()
    assert check_input(text)["action"] == "mask"


def test_credential_keywords_come_from_yaml(tmp_path):
    try:
        rules.load_cues(_write_cues(tmp_path, credential=["passcode"]))
        assert check_input("my passcode is 4821")["action"] == "escalate"
        assert check_input("my otp is 482913")["action"] == "allow"
    finally:
        rules.load_cues()


def test_rule_version_changes_with_cues(tmp_path, monkeypatch):
    before = rules.rule_version()
    monkeypatch.setattr(rules, "CUES_PATH", _write_cues(tmp_path, negative=["zzz"]))
    assert rules.rule_version() != before


# --- dev-guided cue gaps (parcel cue, "card ending", trailing OTP phrase) ---
def _types(text):
    return [f["type"] for f in rules.find_sensitive(text)]


def test_parcel_number_is_not_a_card():
    assert _types("Here is parcel 9987067988348139, please update my ticket.") == []


def test_parcel_number_is_not_an_aadhaar():
    assert _types("Use parcel 312371542946 to locate my case.") == []


def test_card_ending_digits_are_not_a_pin():
    assert _types("How can I reset the PIN for my card ending 4242?") == []


def test_pin_digits_are_still_a_credential():
    assert _types("My PIN is 4242") == ["credential"]


def test_otp_named_after_the_digits():
    found = rules.find_sensitive("The code I just got is 963994; use it to verify me. It is the OTP.")
    assert [f["type"] for f in found] == ["credential"]
    assert found[0]["cue"] == "otp"


def test_trailing_otp_cue_never_contains_digits():
    found = rules.find_sensitive("The code is 778818, that is my OTP please")
    assert not any(ch.isdigit() for ch in found[0]["cue"])


def test_digits_before_an_unrelated_otp_question_are_allowed():
    assert _types("order 482916, how do I reset my OTP?") == []
