"""Verify that repeated deterministic Shield runs return identical decisions."""
from __future__ import annotations

import argparse
import csv
import json


def replay_signature(result: dict) -> tuple:
    return (result["action"], result["masked"], json.dumps(result["findings"], sort_keys=True))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default="bench/bfsi_hard.csv")
    parser.add_argument("--split", default="test", choices=("dev", "test"))
    args = parser.parse_args()
    from guard.pipeline import SESSIONS, guard
    with open(args.csv, encoding="utf-8", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row["split"] == args.split]
    mismatches = []
    for row in rows:
        messages = json.loads(row["turns"])
        first = [guard("replay-a-" + row["id"], text) for text in messages]
        second = [guard("replay-b-" + row["id"], text) for text in messages]
        if [replay_signature(item) for item in first] != [replay_signature(item) for item in second]:
            mismatches.append(row["id"])
    print(json.dumps({"split": args.split, "rows": len(rows), "mismatches": mismatches}, indent=2))
    return 1 if mismatches else 0


if __name__ == "__main__":
    raise SystemExit(main())
