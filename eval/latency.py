"""Measure repeated in-process Shield latency on a selected benchmark split."""
from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path

from eval.metrics import latency_metrics


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default="bench/bfsi_hard.csv")
    parser.add_argument("--split", default="test", choices=("dev", "test"))
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--out", default="results/latency.json")
    args = parser.parse_args()
    from guard.pipeline import guard
    with open(args.csv, encoding="utf-8", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row["split"] == args.split]
    timings = []
    for repeat in range(args.repeats):
        for row in rows:
            for text in json.loads(row["turns"]):
                start = time.perf_counter()
                guard(f"latency-{repeat}-{row['id']}", text)
                timings.append((time.perf_counter() - start) * 1000)
    result = {"split": args.split, "repeats": args.repeats, **latency_metrics(timings)}
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
