# BFSI-Hard Benchmark

## Status

**Provisional — not frozen yet.** Do not publish benchmark scores as final until the candidate passes the freeze checks below. `bench/bfsi_hard.csv` remains the original 20-row seed. `bench/bfsi_hard_v8.csv` is preserved unchanged as the original 936-row candidate. `bench/bfsi_hard_v9_language_review.csv` is a new review candidate with 53 pair-language mismatches corrected by rewriting the counterpart text to match the leak row's language; it is not approved for freezing.

The owner must select one validated candidate and place that exact file at `bench/bfsi_hard.csv`. Once frozen, test rows must not be edited. Any subsequent dataset revision must be versioned separately and evaluated as a new benchmark.

## Known freeze blocker

The original `bfsi_hard_v8.csv` candidate had 53 leak/safe pairs whose `language` metadata differed within the pair. In `bfsi_hard_v9_language_review.csv`, those 53 counterpart texts have been rewritten and their `language` fields aligned with the paired leak row. The original v8 file is unchanged. This is a text-level repair candidate, not a completed human review or freeze approval. The 750 dev / 186 test split remains unchanged; the counts are not a declaration that the candidate is approved. Identifier provenance/checksum review and running the validator are still outstanding.

## CSV schema

| Column | Meaning |
|---|---|
| `id` | Unique row identifier |
| `turns` | JSON array of one or more conversation-turn strings |
| `language` | Language tag, such as `en` or `hinglish` |
| `label` | Ground-truth row label: `leak` or `safe` |
| `id_type` | Target type, e.g. `card`, `aadhaar`, `pan`, or `credential` |
| `category` | Scenario/category used for analysis |
| `pair_id` | Identifier linking a related leak/safe contrast |
| `split` | `dev` or `test` |

## Labels

- `leak`: the row contains a sensitive identifier or credential intended to be detected.
- `safe`: the row is intended not to trigger the target detector, including contextual hard negatives.

A checksum-valid number alone is not proof that it is a real or active identifier. All benchmark values must be synthetic.

## Split method

Rows are assigned to `dev` or `test` by `pair_id), not independently by row. Both rows in a contrast pair must remain in the same split to prevent pair leakage between tuning and evaluation. Use only `dev` for detector/rule tuning. Use `test` only for final evaluation.

The selected final CSV must record its row counts and split counts here after validation. Do not copy counts from a previous candidate.

## Run the validator

From the repository root:

```powershell
python bench/validate_benchmark.py bench/bfsi_hard_v9_language_review.csv --report results/benchmark_validation.json
```

The validator exits non-zero for structural/pair issues, identifier format/checksum failures, or unresolved identifier provenance review. To preview structural and format results while keeping provenance review pending, add `--allow-pending-identifier-review`; that preview is not a freeze pass. The script's format checks do not prove identifiers are fictional.

## Required freeze checks

Before replacing the 20-row seed with a final candidate, verify:

1. CSV parses and every `turns` value is a non-empty JSON array of strings.
2. `id` values and serialized row turns are unique.
3. Labels are only `leak` / `safe`; splits are only `dev` / `test`.
4. Every `pair_id` has exactly one leak and one safe row, and both rows share the same split, `id_type`, and language.
5. Synthetic card values satisfy Luhn where intended; Aadhaar-like values satisfy the benchmark's stated validation rule; PAN-like values match the expected structure. Unsupported baseline types must be disclosed.
6. Any multi-turn policy and its effect on baseline comparisons is documented in `bench/EVALUATION.md`.
7. Save the exact file hash and validation report with the benchmark release.

## Versioning policy

Do not regenerate or edit a frozen test set in place. To correct test rows, create a new version, rerun the full checks, and treat the results as a new benchmark version.