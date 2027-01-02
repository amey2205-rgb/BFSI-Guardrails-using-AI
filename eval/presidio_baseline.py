"""Stateless Presidio baseline for the BFSI-Hard benchmark.

Install optional dependencies from requirements-baselines.txt and install a
spaCy English model before running this module. Only entity types actually
registered with Presidio are requested. Aadhaar, OTP, CVV, and PIN are
explicitly unsupported by this baseline; no custom recognizers are added.

Usage:
    python -m eval.presidio_baseline bench/bfsi_hard.csv --out results/presidio.csv --split dev
"""
from __future__ import annotations

import argparse
import csv
import json
import statistics
import time
from pathlib import Path
from typing import Any

# Presidio's default recognizer set commonly includes CREDIT_CARD. PAN is
# mapped only if a PAN entity is actually registered in this AnalyzerEngine.
ENTITY_MAP = {
    "CREDIT_CARD": "card",
    "IN_PAN": "pan",
    "PAN": "pan",
}
UNSUPPORTED_TYPES = {
    "aadhaar": "unsupported: Aadhaar is deliberately not mapped in this baseline",
    "credential": "unsupported: OTP/CVV/PIN are not mapped",
}


def build_analyzer():
    """Create Presidio's default analyzer; requires an installed spaCy model."""
    from presidio_analyzer import AnalyzerEngine

    return AnalyzerEngine()


def supported_entity_map(analyzer: Any) -> dict[str, str]:
    """Return only mappings whose entity names are registered in Presidio."""
    supported = set(analyzer.get_supported_entities(language="en"))
    return {entity: mapped for entity, mapped in ENTITY_MAP.items() if entity in supported}


def analyze_turn(text: str, analyzer: Any, entity_map: dict[str, str]) -> list[dict[str, Any]]:
    """Analyze one turn independently and return mapped, non-sensitive metadata."""
    if not entity_map:
        return []
    results = analyzer.analyze(text=text, language="en", entities=list(entity_map))
    findings = []
    for result in results:
        mapped_type = entity_map.get(result.entity_type)
        if mapped_type is None:
            continue
        findings.append({
            "type": mapped_type,
            "entity_type": result.entity_type,
            "start": int(result.start),
            "end": int(result.end),
            "score": float(result.score),
        })
    return findings


def turns_of(row: dict[str, str]) -> list[str]:
    if row.get("turns"):
        turns = json.loads(row["turns"])
        if not isinstance(turns, list) or not turns or any(not isinstance(t, str) for t in turns):
            raise ValueError(f"Row {row.get('id', '<unknown>')} has invalid turns JSON")
        return turns
    if "text" in row:
        return [row["text"]]
    raise ValueError(f"Row {row.get('id', '<unknown>')} has neither turns nor text")


def run_row(row: dict[str, str], analyzer: Any, entity_map: dict[str, str]) -> dict[str, Any]:
    started = time.perf_counter()
    # Intentionally stateless: no conversation/session state is shared between turns.
    per_turn = [analyze_turn(turn, analyzer, entity_map) for turn in turns_of(row)]
    findings = [finding for turn_findings in per_turn for finding in turn_findings]
    flagged = any(per_turn)
    expected = "flag" if row.get("label") == "leak" else "allow"
    action = "mask" if flagged else "allow"
    return {
        "id": row.get("id", ""),
        "label": row.get("label", ""),
        "category": row.get("category", ""),
        "language": row.get("language", ""),
        "id_type": row.get("id_type", ""),
        "pair_id": row.get("pair_id", ""),
        "split": row.get("split", ""),
        "expected": expected,
        "action": action,
        "correct": flagged == (expected == "flag"),
        "n_findings": len(findings),
        "latency_ms": round((time.perf_counter() - started) * 1000, 3),
        "finding_types": ";".join(sorted({f["type"] for f in findings})),
    }


def summarise(results: list[dict[str, Any]]) -> dict[str, Any]:
    tp = sum(r["expected"] == "flag" and r["action"] != "allow" for r in results)
    fn = sum(r["expected"] == "flag" and r["action"] == "allow" for r in results)
    fp = sum(r["expected"] == "allow" and r["action"] != "allow" for r in results)
    tn = sum(r["expected"] == "allow" and r["action"] == "allow" for r in results)

    def ratio(n: int, d: int) -> float | None:
        return round(n / d, 4) if d else None

    latencies = sorted(r["latency_ms"] for r in results)
    return {
        "rows": len(results),
        "tp": tp,
        "fn": fn,
        "fp": fp,
        "tn": tn,
        "precision": ratio(tp, tp + fp),
        "recall": ratio(tp, tp + fn),
        "false_positive_rate": ratio(fp, fp + tn),
        "latency_ms_p50": round(statistics.median(latencies), 3) if latencies else None,
        "latency_ms_p95": latencies[min(len(latencies) - 1, int(0.95 * len(latencies)))] if latencies else None,
        "latency_ms_max": latencies[-1] if latencies else None,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path")
    parser.add_argument("--out", default="results/presidio.csv")
    parser.add_argument("--split", choices=("dev", "test"))
    args = parser.parse_args(argv)

    with open(args.csv_path, encoding="utf-8", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if not args.split or row.get("split") == args.split]

    analyzer = build_analyzer()
    entity_map = supported_entity_map(analyzer)
    if not entity_map:
        raise RuntimeError(
            "No supported Presidio entity mappings were found. Check the installed "
            "Presidio recognizers and language model; this baseline does not add custom recognizers."
        )

    results = [run_row(row, analyzer, entity_map) for row in rows]
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "id", "label", "category", "language", "id_type", "pair_id", "split",
        "expected", "action", "correct", "n_findings", "latency_ms", "finding_types",
    ]
    with output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(results)

    summary = summarise(results)
    summary["supported_entity_map"] = entity_map
    summary["unsupported_types"] = UNSUPPORTED_TYPES
    summary["multi_turn_policy"] = "independent turns; row flagged if any turn is flagged"
    print(json.dumps(summary, indent=2))
    print(f"Wrote {len(results)} rows to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
