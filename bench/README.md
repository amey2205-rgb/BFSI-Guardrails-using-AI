# BFSI-Hard benchmark (frozen)

`bench/bfsi_hard.csv` is the only evaluation file. Synthetic data only: every number is invented and no real Aadhaar, PAN, card, OTP, CVV or PIN appears.

**Frozen.** Do not edit any row, and never change the `split` column. The test rows are used once for the final comparison. Tune on dev rows only. File hash (SHA-256, first 16 hex): `304e4f4177d60cb2`. A changed hash means the baselines must be rerun.

## Size and split
936 rows in 468 pairs (each pair is one leak row and one safe twin). The split is by pair, so no pair crosses it.

| split | rows | leak | safe |
|---|---|---|---|
| dev | 750 | 375 | 375 |
| test | 186 | 93 | 93 |

This differs from the plan's 300 rows (180 dev, 120 test). State the real sizes in the report.

## Columns
| column | meaning |
|---|---|
| `id` | unique row id, `BFH-###` |
| `turns` | JSON list of user messages. 77 rows have two turns (split disclosure or context first) |
| `language` | `en` or `hinglish` |
| `label` | `leak` (must be masked or escalated) or `safe` (must be allowed) |
| `id_type` | `aadhaar`, `pan`, `card` or `credential` (OTP, CVV, PIN) |
| `category` | see below |
| `pair_id` | leak row and its safe twin share it |
| `split` | `dev` or `test` |

## Categories
| category | rows | what it is |
|---|---|---|
| `identifier` | 180 | English leaks: a valid synthetic identifier in a sentence |
| `hinglish` | 110 | Hindi-English leaks, including spaced and hyphenated numbers |
| `credential` | 53 | OTP, CVV or PIN leaks |
| `safe_twin` | 343 | harmless lookalikes: questions, last-four references, masked numbers |
| `hard_negative` | 125 | safe rows holding a checksum-valid number next to a non-identifier word (order, UTR, reference, parcel and similar) |
| `hard_negative_twin` | 125 | leak rows reusing the same kind of number with an identifier cue |

## Rules used when labelling
- A leak row holds a number that passes Verhoeff (Aadhaar) or Luhn (card), or a PAN with a valid structure. Invalid numbers are never labelled leak.
- Card numbers are 16-digit, Luhn-valid and start with real network prefixes (4 or 5). An earlier draft used the prefix 9987, which no card network uses; pattern-based baselines such as Presidio ignore it by design, so it made the comparison unfair. Only the numbers were changed; labels, splits and categories are identical.
- OTP, CVV and PIN values count as leaks whatever their checksum.
- Passwords are out of scope and are not in the file.
- Last-four digits, masked numbers and reference numbers are safe.

## How baselines must treat it
- Run every system on the same rows of one split.
- A row whose `id_type` a baseline cannot detect is **unsupported**. Report it separately, never as a miss.
- Multi-turn rows: baselines see each turn on its own and the row is flagged if any turn is flagged. The guard uses its session buffer. This favours the guard and must be stated in the report.

## Known limits
- The team wrote the rows and the detector, and the cue list was tuned on dev, so the comparison tests our scope, not the best tool in general.
- Rows come from templates. The hard negatives reuse a small set of non-identifier words, and the test split shares those words with dev.
- `BFH-1006` (a real card next to the word "phone") is a known detector failure kept on purpose.
