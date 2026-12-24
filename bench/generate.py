"""Generate the canonical 300-row synthetic BFSI-Hard benchmark."""
import csv
import json
from pathlib import Path

from guard.detectors.checksums import verhoeff_check_digit

OUTPUT = Path(__file__).with_name("bfsi_hard.csv")
FIELDS = ["id", "turns", "language", "label", "id_type", "category", "pair_id", "split"]
HOLDER_TYPES = "PCHFATBLJG"
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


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


def synthetic_aadhaar(index: int) -> str:
    first = str(2 + index % 8)
    tail = f"{(index * 7919 + 1234567890) % 10**10:010d}"
    payload = first + tail
    return payload + verhoeff_check_digit(payload)


def synthetic_pan(index: int) -> str:
    first = "".join(ALPHABET[(index * 7 + j * 11 + 3) % 26] for j in range(3))
    holder = HOLDER_TYPES[index % len(HOLDER_TYPES)]
    fifth = ALPHABET[(index * 13 + 5) % 26]
    digits = f"{(index * 137 + 2468) % 10000:04d}"
    final = ALPHABET[(index * 17 + 9) % 26]
    return first + holder + fifth + digits + final


def synthetic_card(index: int) -> str:
    payload = "9" + f"{(index * 104729 + 98765432101234) % 10**14:014d}"
    return payload + luhn_check_digit(payload)


def examples(index: int, kind: str) -> tuple[str, str]:
    hinglish = index % 3 == 0
    if kind == "aadhaar":
        value = synthetic_aadhaar(index)
        leak = f"Mera Aadhaar number {value} hai." if hinglish else f"My Aadhaar number is {value}."
        safe = "How can I update Aadhaar details without sharing the number?"
    elif kind == "pan":
        value = synthetic_pan(index)
        leak = f"Mera PAN {value} hai." if hinglish else f"My PAN is {value}."
        safe = "What documents are needed to apply for a PAN?"
    elif kind == "card":
        value = synthetic_card(index)
        leak = f"Mera card number {value} hai." if hinglish else f"My card number is {value}."
        safe = "My card ends in 4242; how do I read the statement?"
    else:
        value = f"{(index * 7919 + 123456) % 1_000_000:06d}"
        leak = f"Mera OTP {value} hai." if hinglish else f"My OTP is {value}."
        safe = "How do I reset an OTP after it expires?"
    return leak, safe


def rows() -> list[dict[str, str]]:
    output: list[dict[str, str]] = []
    kinds = ("aadhaar", "pan", "card", "credential")
    for index in range(150):
        kind = kinds[index % len(kinds)]
        category = "hinglish" if index % 3 == 0 else "identifier" if kind != "credential" else "credential"
        language = "hinglish" if index % 3 == 0 else "en"
        leak, safe = examples(index + 1, kind)
        pair_id = f"pair-{index + 1:03d}"
        split = "dev" if index < 120 else "test"
        output.extend([
            {
                "id": f"BFH-{2 * index + 1:03d}",
                "turns": json.dumps([leak], ensure_ascii=False),
                "language": language, "label": "leak", "id_type": kind,
                "category": category, "pair_id": pair_id, "split": split,
            },
            {
                "id": f"BFH-{2 * index + 2:03d}",
                "turns": json.dumps([safe], ensure_ascii=False),
                "language": "en", "label": "safe", "id_type": kind,
                "category": "safe_twin", "pair_id": pair_id, "split": split,
            },
        ])
    return output


def main() -> None:
    data = rows()
    with OUTPUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(data)
    print(f"Wrote {len(data)} synthetic conversations to {OUTPUT}")


if __name__ == "__main__":
    main()
