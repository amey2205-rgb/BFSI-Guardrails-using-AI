"""Run a benchmark CSV through the guard and write per-row results plus a summary.

python -m eval.run_batch bench/bfsi_hard.csv --out results/dev.csv
python -m eval.run_batch bench/bfsi_hard.csv --url http://127.0.0.1:8000 --check-replay

Input: either `turns` (JSON list) + `label` (leak|safe), or `text` + `expected_action`.
A row is "flagged" when any turn returns mask or escalate.
"""
import argparse
import csv
import json
import statistics
import sys
import time
from pathlib import Path

import httpx

RANK = {"allow": 0, "mask": 1, "escalate": 2}
OUT_FIELDS = ["id", "label", "category", "language", "id_type", "pair_id", "split",
              "expected", "action", "correct", "n_findings", "latency_ms", "rule_version", "masked"]


def turns_of(row: dict) -> list[str]:
    return json.loads(row["turns"]) if row.get("turns") else [row["text"]]


def expected_of(row: dict) -> str:
    if row.get("label"):
        return "flag" if row["label"] == "leak" else "allow"
    return "allow" if row["expected_action"] == "allow" else "flag"


def make_runner(url: str | None):
    if url:
        client = httpx.Client(base_url=url, timeout=10)

        def call(sid: str, text: str) -> dict:
            t0 = time.perf_counter()
            result = client.post("/guard", json={"session_id": sid, "text": text}).json()
            result["latency_ms"] = round((time.perf_counter() - t0) * 1000, 3)
            return result
        return call, lambda: None

    from guard.pipeline import SESSIONS, guard
    return guard, SESSIONS.reset


def run_rows(rows: list[dict], call, tag: str = "r") -> list[dict]:
    out = []
    for row in rows:
        sid = f"{tag}-{row['id']}"
        results = [call(sid, text) for text in turns_of(row)]
        final = max(results, key=lambda r: RANK[r["action"]])
        flagged = final["action"] != "allow"
        expected = expected_of(row)
        out.append({
            "id": row["id"], "label": row.get("label", ""), "category": row.get("category", ""),
            "language": row.get("language", ""), "id_type": row.get("id_type", ""),
            "pair_id": row.get("pair_id", ""), "split": row.get("split", ""),
            "expected": expected, "action": final["action"],
            "correct": flagged == (expected == "flag"),
            "n_findings": sum(len(r["findings"]) for r in results),
            "latency_ms": round(sum(r.get("latency_ms") or 0 for r in results), 3),
            "rule_version": results[-1]["rule_version"], "masked": results[-1]["masked"],
        })
    return out


def summarise(results: list[dict]) -> dict:
    tp = sum(r["expected"] == "flag" and r["action"] != "allow" for r in results)
    fn = sum(r["expected"] == "flag" and r["action"] == "allow" for r in results)
    fp = sum(r["expected"] == "allow" and r["action"] != "allow" for r in results)
    tn = sum(r["expected"] == "allow" and r["action"] == "allow" for r in results)
    lat = sorted(r["latency_ms"] for r in results)

    def ratio(a: int, b: int) -> float | None:
        return round(a / b, 4) if b else None

    return {
        "rows": len(results), "tp": tp, "fn": fn, "fp": fp, "tn": tn,
        "precision": ratio(tp, tp + fp), "recall": ratio(tp, tp + fn),
        "false_positive_rate": ratio(fp, fp + tn),
        "latency_ms_p50": round(statistics.median(lat), 3) if lat else None,
        "latency_ms_p95": lat[min(len(lat) - 1, int(0.95 * len(lat)))] if lat else None,
        "latency_ms_max": lat[-1] if lat else None,
    }


def replay_mismatches(first: list[dict], second: list[dict]) -> list[str]:
    return [a["id"] for a, b in zip(first, second, strict=True)
            if (a["action"], a["masked"], a["n_findings"]) != (b["action"], b["masked"], b["n_findings"])]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("csv_path")
    p.add_argument("--out", default="results/run.csv")
    p.add_argument("--url", help="use a running API instead of calling the guard in-process")
    p.add_argument("--split", help="only rows with this split value (e.g. dev)")
    p.add_argument("--check-replay", action="store_true", help="run twice and compare outputs")
    args = p.parse_args(argv)

    with open(args.csv_path, encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if not args.split or r.get("split") == args.split]
    call, reset = make_runner(args.url)
    results = run_rows(rows, call)

    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=OUT_FIELDS)
        writer.writeheader()
        writer.writerows(results)

    summary = summarise(results)
    if args.check_replay:
        reset()
        summary["replay_mismatches"] = replay_mismatches(results, run_rows(rows, call, tag="b"))
    wrong = [r["id"] for r in results if not r["correct"]]
    summary["wrong_rows"] = wrong
    print(json.dumps(summary, indent=2))
    print(f"wrote {path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
