"""Structural checks for the canonical synthetic benchmark."""
import csv
import json
from pathlib import Path

from bench.generate import rows


def test_generator_is_deterministic_and_has_300_rows():
    assert rows() == rows()
    assert len(rows()) == 300


def test_pairs_stay_in_same_split_and_labels_are_balanced():
    data = rows()
    groups = {}
    for row in data:
        groups.setdefault(row["pair_id"], []).append(row)
    assert len(groups) == 150
    assert all(len(pair) == 2 for pair in groups.values())
    assert all({item["label"] for item in pair} == {"leak", "safe"} for pair in groups.values())
    assert all(len({item["split"] for item in pair}) == 1 for pair in groups.values())


def test_canonical_csv_matches_generator():
    path = Path(__file__).resolve().parents[1] / "bench" / "bfsi_hard.csv"
    with path.open(encoding="utf-8", newline="") as handle:
        saved = list(csv.DictReader(handle))
    assert saved == rows()
    assert all(isinstance(json.loads(row["turns"]), list) for row in saved)
