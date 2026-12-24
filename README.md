# BFSI Guardrails using AI

A deterministic, context-aware safety layer for Indian banking conversations. The **Shield** detects and masks sensitive identifiers before text reaches a downstream assistant. The **Exam** benchmark measures detection quality, false positives, reproducibility and latency on synthetic conversations.

## Repository map

- `.github/workflows/` — GitHub Actions quality checks.
- `api/` — FastAPI service entry point.
- `guard/` — Shield pipeline, decision policy, masking, sessions, audit and detector.
- `bench/` — deterministic generator and the canonical 300-row synthetic benchmark.
- `eval/` — Presidio and Indic PII baselines, metrics, batch evaluation, latency and replay.
- `tests/` — automated regression and API tests.
- `ui/` — Streamlit demonstration.
- `docs/` — architecture and shared contract.
- `results/` — generated CSV tables and charts (never hand-edit measured results).

## Requirements

Python 3.11 or newer. The core Shield does not require evaluation or UI packages.

### Install core dependencies

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Run the API

```powershell
uvicorn api.main:app --reload
```

Open http://127.0.0.1:8000/docs and try `POST /guard`. Use synthetic values only.

### Run the Streamlit demonstration

In a second terminal:

```powershell
python -m pip install -r requirements-ui.txt
streamlit run ui/app.py
```

### Generate the benchmark

```powershell
python -m bench.generate
```

The generator writes the single official dataset to `bench/bfsi_hard.csv` (300 synthetic conversations, 150 leak/safe pairs). It is deterministic. The `dev` and `test` partitions are pair-preserving; do not tune rules against the held-out `test` partition.

### Run tests and lint

```powershell
ruff check .
pytest -q
```

### Run the in-process benchmark

```powershell
python -m eval.run_batch bench/bfsi_hard.csv --out results/dev.csv --split dev --check-replay
```

To evaluate against a running API:

```powershell
python -m eval.run_batch bench/bfsi_hard.csv --url http://127.0.0.1:8000 --out results/api.csv
```

### Run comparative evaluation

Install optional comparison dependencies:

```powershell
python -m pip install -r requirements-eval.txt
```

Presidio may require its spaCy English model. Install it once if your local Presidio setup requests it:

```powershell
python -m spacy download en_core_web_lg
```

Then run:

```powershell
python -m eval.run_all --csv bench/bfsi_hard.csv --split test
python -m eval.latency --csv bench/bfsi_hard.csv --split test
python -m eval.replay --csv bench/bfsi_hard.csv --split test
```

The evaluation scripts write actual measurements to `results/`. Do not present unrun or placeholder values as research results.

## Configuration

- `guard/cues.yaml` controls positive, negative, Hinglish and credential cues plus context windows.
- `GUARD_HMAC_KEY` (legacy alias `GUARD_LOG_KEY`) controls stable HMAC session identifiers in audit logs. Set a strong secret locally; never commit it.
- `GUARD_LOG` overrides the audit log path (default: `logs/decisions.jsonl`).
- `GUARD_API` sets the API address used by the Streamlit UI.

A change to detector code or cue configuration changes the 12-character rule-version fingerprint.

## Current limitations

- This is a research prototype, not a certified banking or compliance product.
- The benchmark is synthetic and cannot establish real-world production performance.
- A checksum is a format-integrity signal, not proof that an identifier exists or belongs to a person.
- Split identifiers are recognised only after sufficient fragments arrive. The first fragment may already have been forwarded; later masked history cannot recall it.
- Session fragments are in-memory and process-local.
- Optional baselines have different coverage and language support; compare their results on the same frozen split and document package versions.
- No LLM is required for the deterministic Shield decision. Any downstream LLM must receive masked text only.

## Security and data handling

Never use real customer Aadhaar, PAN, card, OTP, CVV, PIN, account or credential values in tests, benchmark data, screenshots or logs. Audit events contain decision metadata and an HMAC-derived session token, not raw message text.

## Contribution workflow

Use feature branches and pull requests. Keep `main` stable, preserve existing regression tests, and require Ruff and pytest to pass before merging.
