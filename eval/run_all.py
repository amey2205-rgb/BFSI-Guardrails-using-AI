"""Run Shield and optional PII baselines on the same frozen benchmark split."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from eval.metrics import classification_metrics


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default="bench/bfsi_hard.csv")
    parser.add_argument("--split", default="test", choices=("dev", "test"))
    parser.add_argument("--out", default="results/comparison.csv")
    args = parser.parse_args()
    with open(args.csv, encoding="utf-8", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row["split"] == args.split]

    from guard.pipeline import guard
    systems = {"shield": lambda text: guard("eval-" + str(id(text)), text)["action"] != "allow"}
    optional = []
    for name, module in (("presidio", "eval.presidio_baseline"), ("indic_pii", "eval.indic_pii_baseline")):
        try:
            imported = __import__(module, fromlist=["detect"])
            systems[name] = imported.detect
        except (ImportError, RuntimeError, AttributeError, TypeError) as exc:
            optional.append(f"{name}: unavailable ({type(exc).__name__}: {exc})")

    output = []
    for name, detect in systems.items():
        expected, predicted = [], []
        try:
            for row in rows:
                messages = json.loads(row["turns"])
                flagged = any(bool(detect(message)) for message in messages)
                expected.append(row["label"] == "leak")
                predicted.append(flagged)
        except (ImportError, RuntimeError, AttributeError, TypeError) as exc:
            optional.append(f"{name}: skipped ({type(exc).__name__}: {exc})")
            continue
        metrics = classification_metrics(expected, predicted)
        output.append({"system": name, "split": args.split, **metrics})

    if not output:
        raise RuntimeError("No evaluation system completed successfully.")
    path = Path(args.out)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(output[0]))
        writer.writeheader()
        writer.writerows(output)
    print(json.dumps({"results": output, "optional_baselines": optional}, indent=2))
    print(f"Wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
