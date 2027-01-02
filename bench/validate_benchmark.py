#!/usr/bin/env python3
"""Validate structural integrity of a BFSI-Hard benchmark CSV.

This validator does not prove that an identifier is fictional. Identifier-like
values must still be reviewed against the synthetic-data provenance before freeze.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

REQUIRED = {"id", "turns", "language", "label", "id_type", "category", "pair_id", "split"}
PAN_RE = re.compile(r"(?<![A-Z0-9])[A-Z]{5}[0-9]{4}[A-Z](?![A-Z0-9])")
AADHAAR_RE = re.compile(r"(?<!\d)(?:\d[\s-]*){12}(?!\d)")
LONG_DIGITS_RE = re.compile(r"(?<!\d)(?:\d[\s-]*){13,19}(?!\d)")

# Verhoeff tables for checking 12-digit Aadhaar-like strings.
_D = [
    [0,1,2,3,4,5,6,7,8,9], [1,2,3,4,0,6,7,8,9,5],
    [2,3,4,0,1,7,8,9,5,6], [3,4,0,1,2,8,9,5,6,7],
    [4,0,1,2,3,9,5,6,7,8], [5,9,8,7,6,0,4,3,2,1],
    [6,5,9,8,7,1,0,4,3,2], [7,6,5,9,8,2,1,0,4,3],
    [8,7,6,5,9,3,2,1,0,4], [9,8,7,6,5,4,3,2,1,0],
]
_P = [
    [0,1,2,3,4,5,6,7,8,9], [1,5,7,6,2,8,3,0,9,4],
    [5,8,0,3,7,9,6,1,4,2], [8,9,1,6,0,4,3,5,2,7],
    [9,4,5,3,1,2,6,8,7,0], [4,2,8,6,5,7,3,9,0,1],
    [2,7,9,3,8,0,6,4,1,5], [7,0,4,6,9,1,3,2,5,8],
]
_INV = [0,4,3,2,1,5,6,7,8,9]


def verhoeff_valid(value: str) -> bool:
    c = 0
    for i, char in enumerate(reversed(value)):
        c = _D[c][_P[(i + 1) % 8][int(char)]]
    return c == 0


def luhn_valid(value: str) -> bool:
    digits = [int(c) for c in value if c.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for offset, digit in enumerate(reversed(digits)):
        if offset % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def compact_digits(value: str) -> str:
    return "".join(c for c in value if c.isdigit())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--report", type=Path, help="Write a JSON validation report.")
    parser.add_argument(
        "--allow-pending-identifier-review",
        action="store_true",
        help="Preview structural/format results without failing only because provenance review is pending.",
    )
    args = parser.parse_args()

    errors: list[str] = []
    warnings: list[str] = []
    pending_identifier_review: list[dict[str, str]] = []

    try:
        with args.csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            fields = set(reader.fieldnames or [])
            missing = sorted(REQUIRED - fields)
            if missing:
                print(f"FAIL: missing required columns: {missing}", file=sys.stderr)
                return 2
            rows = list(reader)
    except (OSError, csv.Error) as exc:
        print(f"FAIL: cannot read CSV: {exc}", file=sys.stderr)
        return 2

    ids = [row["id"].strip() for row in rows]
    duplicates = sorted(value for value, count in Counter(ids).items() if value and count > 1)
    if any(not value for value in ids):
        errors.append("One or more rows have an empty id.")
    if duplicates:
        errors.append(f"Duplicate row IDs: {duplicates[:20]}")

    serialized_turns: Counter[str] = Counter()
    pairs: dict[str, list[dict[str, str]]] = defaultdict(list)
    label_counts = Counter()
    split_counts = Counter()
    language_counts = Counter()
    identifier_counts = Counter()
    format_failures: list[dict[str, str]] = []

    for line_no, row in enumerate(rows, start=2):
        row_id = row["id"].strip()
        label = row["label"].strip().lower()
        split = row["split"].strip().lower()
        language = row["language"].strip().lower()
        pair_id = row["pair_id"].strip()
        label_counts[label] += 1
        split_counts[split] += 1
        language_counts[language] += 1

        if label not in {"leak", "safe"}:
            errors.append(f"Line {line_no} ({row_id}): invalid label {label!r}.")
        if split not in {"dev", "test"}:
            errors.append(f"Line {line_no} ({row_id}): invalid split {split!r}.")
        if not language or not pair_id:
            errors.append(f"Line {line_no} ({row_id}): language and pair_id must be non-empty.")

        try:
            turns = json.loads(row["turns"])
            if not isinstance(turns, list) or not turns or any(not isinstance(t, str) or not t.strip() for t in turns):
                raise ValueError("turns must be a non-empty JSON array of non-empty strings")
            serialized_turns[json.dumps(turns, ensure_ascii=False, separators=(",", ":"))] += 1
        except (json.JSONDecodeError, ValueError) as exc:
            errors.append(f"Line {line_no} ({row_id}): invalid turns JSON: {exc}")
            turns = []

        pairs[pair_id].append(row)

        text = " ".join(turns)
        kind = row["id_type"].strip().lower()
        if label == "leak" and kind == "card":
            candidates = LONG_DIGITS_RE.findall(text)
            if not candidates:
                warnings.append(f"{row_id}: card leak has no 13–19 digit candidate detected; manual review required.")
                pending_identifier_review.append({"id": row_id, "type": "card", "status": "manual_review"})
            for candidate in candidates:
                value = compact_digits(candidate)
                identifier_counts["card_candidates"] += 1
                if not luhn_valid(value):
                    format_failures.append({"id": row_id, "type": "card", "reason": "Luhn check failed"})
                pending_identifier_review.append({"id": row_id, "type": "card", "status": "manual_review"})
        elif label == "leak" and kind == "aadhaar":
            candidates = AADHAAR_RE.findall(text)
            if not candidates:
                warnings.append(f"{row_id}: Aadhaar-like leak has no 12-digit candidate detected; manual review required.")
                pending_identifier_review.append({"id": row_id, "type": "aadhaar", "status": "manual_review"})
            for candidate in candidates:
                value = compact_digits(candidate)
                identifier_counts["aadhaar_candidates"] += 1
                if len(value) != 12:
                    format_failures.append({"id": row_id, "type": "aadhaar", "reason": "Expected 12 digits"})
                elif not verhoeff_valid(value):
                    format_failures.append({"id": row_id, "type": "aadhaar", "reason": "Verhoeff checksum failed"})
                pending_identifier_review.append({"id": row_id, "type": "aadhaar", "status": "manual_review"})
        elif label == "leak" and kind == "pan":
            candidates = PAN_RE.findall(text.upper())
            if not candidates:
                format_failures.append({"id": row_id, "type": "pan", "reason": "Expected PAN-like structure not found"})
            for _ in candidates:
                identifier_counts["pan_candidates"] += 1
                pending_identifier_review.append({"id": row_id, "type": "pan", "status": "manual_review"})

    duplicate_turns = [value for value, count in serialized_turns.items() if count > 1]
    if duplicate_turns:
        errors.append(f"Duplicate serialized turn arrays: {len(duplicate_turns)} value(s).")

    for pair_id, members in sorted(pairs.items()):
        if len(members) != 2:
            errors.append(f"{pair_id}: expected exactly 2 rows, found {len(members)}.")
            continue
        labels = [member["label"].strip().lower() for member in members]
        if sorted(labels) != ["leak", "safe"]:
            errors.append(f"{pair_id}: expected exactly one leak and one safe row, found {labels}.")
        for field in ("split", "id_type", "language"):
            values = {member[field].strip().lower() for member in members}
            if len(values) != 1:
                errors.append(f"{pair_id}: paired rows disagree on {field}: {sorted(values)}.")

    if format_failures:
        errors.append(f"{len(format_failures)} identifier format/checksum failure(s); inspect report.")
    if pending_identifier_review and not args.allow_pending_identifier_review:
        errors.append(
            f"{len(pending_identifier_review)} identifier occurrence(s) require provenance/manual review; "
            "format checks cannot prove values are synthetic."
        )

    report = {
        "csv_path": str(args.csv_path),
        "rows": len(rows),
        "pairs": len(pairs),
        "label_counts": dict(sorted(label_counts.items())),
        "split_counts": dict(sorted(split_counts.items())),
        "language_counts": dict(sorted(language_counts.items())),
        "identifier_candidate_counts": dict(sorted(identifier_counts.items())),
        "identifier_format_failures": format_failures,
        "identifier_manual_review": pending_identifier_review,
        "errors": errors,
        "warnings": warnings,
        "status": "PASS" if not errors else "FAIL",
        "note": "Format/checksum validation does not establish that values are fictional or unused.",
    }
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
