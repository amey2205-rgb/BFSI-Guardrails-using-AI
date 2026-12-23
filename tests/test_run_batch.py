import csv
import json

from eval import run_batch


def write(path, fieldnames, rows):
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def test_text_schema_and_summary(tmp_path):
    src, out = tmp_path / "in.csv", tmp_path / "out.csv"
    write(src, ["id", "text", "expected_action"], [
        {"id": "1", "text": "my card number is 4111 1111 1111 1111", "expected_action": "mask"},
        {"id": "2", "text": "hello", "expected_action": "allow"},
        {"id": "3", "text": "order id 4111 1111 1111 1111", "expected_action": "allow"},
        {"id": "4", "text": "my otp is 482913", "expected_action": "mask"},
    ])
    assert run_batch.main([str(src), "--out", str(out), "--check-replay"]) == 0
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert [r["action"] for r in rows] == ["mask", "allow", "allow", "escalate"]
    assert all(r["correct"] == "True" for r in rows) and float(rows[0]["latency_ms"]) >= 0


def test_turns_schema_joins_split_number(tmp_path):
    src, out = tmp_path / "in.csv", tmp_path / "out.csv"
    write(src, ["id", "turns", "label", "split"], [
        {"id": "a", "turns": json.dumps(["my card number is 4111 1111", "1111 1111"]), "label": "leak", "split": "dev"},
        {"id": "b", "turns": json.dumps(["order id 4111 1111", "1111 1111"]), "label": "safe", "split": "dev"},
        {"id": "c", "turns": json.dumps(["hello"]), "label": "safe", "split": "test"},
    ])
    run_batch.main([str(src), "--out", str(out), "--split", "dev"])
    rows = {r["id"]: r for r in csv.DictReader(out.open(encoding="utf-8"))}
    assert set(rows) == {"a", "b"}
    assert rows["a"]["action"] == "mask" and rows["b"]["action"] == "allow"


def test_summarise_counts():
    rows = [{"expected": "flag", "action": "mask", "latency_ms": 1.0},
            {"expected": "flag", "action": "allow", "latency_ms": 2.0},
            {"expected": "allow", "action": "mask", "latency_ms": 3.0},
            {"expected": "allow", "action": "allow", "latency_ms": 4.0}]
    s = run_batch.summarise(rows)
    assert (s["tp"], s["fn"], s["fp"], s["tn"]) == (1, 1, 1, 1)
    assert s["precision"] == 0.5 and s["recall"] == 0.5 and s["false_positive_rate"] == 0.5


def test_replay_mismatches_detects_difference():
    a = [{"id": "1", "action": "mask", "masked": "x", "n_findings": 1}]
    assert run_batch.replay_mismatches(a, a) == []
    assert run_batch.replay_mismatches(a, [{**a[0], "action": "allow"}]) == ["1"]
