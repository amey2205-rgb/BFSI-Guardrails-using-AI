"""Metric helpers for binary leak detection."""
from __future__ import annotations

import statistics
from collections.abc import Iterable


def classification_metrics(expected: Iterable[bool], predicted: Iterable[bool]) -> dict:
    pairs = list(zip(expected, predicted, strict=True))
    tp = sum(a and b for a, b in pairs)
    tn = sum(not a and not b for a, b in pairs)
    fp = sum(not a and b for a, b in pairs)
    fn = sum(a and not b for a, b in pairs)

    def ratio(n: int, d: int) -> float:
        return n / d if d else 0.0

    precision = ratio(tp, tp + fp)
    recall = ratio(tp, tp + fn)
    return {
        "rows": len(pairs), "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "accuracy": ratio(tp + tn, len(pairs)),
        "precision": precision, "recall": recall,
        "f1": ratio(2 * precision * recall, precision + recall),
        "specificity": ratio(tn, tn + fp),
        "false_positive_rate": ratio(fp, fp + tn),
    }


def latency_metrics(values: Iterable[float]) -> dict:
    ordered = sorted(values)
    if not ordered:
        return {"count": 0, "mean_ms": None, "p50_ms": None, "p95_ms": None, "max_ms": None}
    return {
        "count": len(ordered), "mean_ms": round(statistics.mean(ordered), 4),
        "p50_ms": round(statistics.median(ordered), 4),
        "p95_ms": round(ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))], 4),
        "max_ms": round(ordered[-1], 4),
    }
