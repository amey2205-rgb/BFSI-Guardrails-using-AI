# Benchmark Evaluation Policy

## Install the optional Presidio baseline

From the project root and with the project virtual environment activated:

```powershell
python -m pip install -r requirements-baselines.txt
python -m spacy download en_core_web_lg
```

If the large English model is unsuitable for your machine, install `en_core_web_sm` and configure Presidio's NLP engine to use that model before running the baseline. Do not add custom Aadhaar, OTP, CVV, or PIN recognizers under this task; their absence is an explicit baseline limitation.

Run the development split first:

```powershell
python -m eval.presidio_baseline bench/bfsi_hard.csv --out results/presidio_dev.csv --split dev
```

Only run `--split test` after the benchmark owner has approved and frozen the exact CSV.

## Row-level decision for multi-turn conversations

The `turns` column is a JSON array. For **stateless external baselines**, analyze each turn independently, without carrying detector state from one turn to the next. Flag the benchmark row if **any** turn is flagged:

`row_flagged = any(turn_flagged for turn in turns)`

A row-level leak is detected when at least one turn is flagged. A safe row is a false positive when at least one turn is flagged.

## Fairness caveat

This rule can disadvantage stateless baselines on split-across-turn examples because they do not combine fragments or preserve conversational context. Report the number of multi-turn rows and disclose this limitation alongside the metrics. Do not present these results as a like-for-like comparison with a stateful detector unless the state-handling difference is explicitly discussed.

The in-project guard runner currently calls the guard with a shared session ID for turns in the same row, so session state can carry across turns. The Presidio baseline in `eval/presidio_baseline.py` is stateless and analyzes each turn independently. Keep this difference visible in every benchmark report.

## Metrics

Report row-level precision, recall, and false-positive rate using the ground-truth `label`. Also report latency and the exact benchmark version/hash. For the Presidio baseline, latency is the total time to analyze all turns in a row.

## Split discipline

Use `dev` for tuning only. Do not alter rules based on `test` outcomes. Keep paired leak/safe rows in the same split.