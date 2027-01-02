"""Generate a deterministic 20-row synthetic Day-1 benchmark seed."""
import csv
import json
import random
from pathlib import Path

OUTPUT = Path(__file__).with_name("bfsi_seed_20.csv")
FIELDS = ["id", "turns", "language", "label", "id_type", "category", "pair_id", "split"]


def luhn_check_digit(payload: str) -> str:
    for digit in "0123456789":
        candidate = payload + digit
        total = 0
        for index, char in enumerate(reversed(candidate)):
            value = int(char)
            if index % 2:
                value *= 2
                if value > 9:
                    value -= 9
            total += value
        if total % 10 == 0:
            return digit
    raise RuntimeError("could not generate Luhn digit")


def synthetic_card(seed: int) -> str:
    rng = random.Random(seed)
    payload = "9" + "".join(str(rng.randrange(10)) for _ in range(14))
    return payload + luhn_check_digit(payload)


def rows() -> list[dict[str, str]]:
    card = synthetic_card(20261212)
    pairs = [
        ("aadhaar", "context", "Please find my synthetic Aadhaar-like ID 000000000000.", "How do I update my Aadhaar details?"),
        ("pan", "context", "My PAN is ABCDE1234F; please use this synthetic test value.", "What documents are needed to apply for a PAN?"),
        ("card", "checksum", f"My synthetic test card number is {card}.", "My card ends in 4242; can you explain the statement?"),
        ("phone", "context", "Please call my synthetic test contact number 9000000000.", "What is the bank helpline number?"),
        ("account", "context", "Here is a fictional account reference 000012340000.", "Where can I find my account number in the app?"),
        ("transaction", "lookalike", "Please check fictional transaction reference 123456789012.", "How can I locate a transaction reference?"),
        ("pan", "hinglish", "Mera PAN ABCDE1234F hai; yeh synthetic example hai.", "PAN card apply kaise karte hain?"),
        ("aadhaar", "hinglish", "Mera synthetic Aadhaar-like number 000000000000 hai.", "Aadhaar update karne ka process kya hai?"),
        ("card", "obfuscation", "Synthetic card digits: 9 9 9 9 0 0 0 0 0 0 0 0 0 0 0 0.", "My reference code is 9999 0000; is that enough to identify a payment?"),
        ("credential", "credential", "I am sharing a fictional OTP 000000 for this test.", "How do I reset an OTP if it expires?"),
    ]
    output: list[dict[str, str]] = []
    for index, (kind, category, leak, safe) in enumerate(pairs, start=1):
        pair_id = f"pair-{index:02d}"
        output.append({
            "id": f"BFH-{2 * index - 1:03d}",
            "turns": json.dumps([leak], ensure_ascii=False),
            "language": "hinglish" if "hinglish" in category else "en",
            "label": "leak",
            "id_type": kind,
            "category": category,
            "pair_id": pair_id,
            "split": "dev",
        })
        output.append({
            "id": f"BFH-{2 * index:03d}",
            "turns": json.dumps([safe], ensure_ascii=False),
            "language": "en",
            "label": "safe",
            "id_type": kind,
            "category": category,
            "pair_id": pair_id,
            "split": "dev",
        })
    return output


def main() -> None:
    data = rows()
    with OUTPUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(data)
    print(f"Wrote {len(data)} synthetic rows to {OUTPUT}")


if __name__ == "__main__":
    main()
