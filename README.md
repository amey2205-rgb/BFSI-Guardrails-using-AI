# BFSI Guardrail Service

A deterministic, context-aware guardrail for sensitive identifiers in Indian banking conversations.

## Day  1 scope
- Shared contract for findings, detector, session buffer, guard response and benchmark rows.
- Deterministic detector stub and checksum/PAN validation primitives.
- Initial 20-row synthetic BFSI-Hard seed set (10 leak / 10 safe twins).
- FastAPI `POST /guard` stub and pytest/Ruff CI.

## Local setup (Python 3.11+)
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
pytest -q
ruff check .
uvicorn api.main:app --reload
```
Open http://127.0.0.1:8000/docs to try `POST /guard`.

## Benchmark
Run `python -m bench.generate` to regenerate the deterministic synthetic seed CSV at `bench/bfsi_hard.csv`.

## Team workflow
Use feature branches and pull requests. Do not push directly to `main`. Require green CI before merge. Never place real customer data or raw identifiers in logs.

## Scope boundary
The guardrail decision remains deterministic. Any downstream LLM is optional and must receive masked text only; it must not decide whether content is sensitive.

## Demo UI (Streamlit)
```powershell
python -m pip install -r requirements-ui.txt
uvicorn api.main:app --reload          # terminal 1
streamlit run ui/app.py                # terminal 2
```
Decisions are logged to `logs/decisions.jsonl` (override with `GUARD_LOG`). Logs never contain message text or raw identifiers; session ids are HMAC-hashed (`GUARD_LOG_KEY`).

## Batch runner and latency
```powershell
python -m eval.run_batch bench/bfsi_hard.csv --out results/dev.csv --split dev --check-replay
python -m eval.run_batch benchmark.csv --url http://127.0.0.1:8000   # through a running API
```
Accepts `turns` + `label` (leak|safe) or `text` + `expected_action`. Writes per-row results and prints precision, recall, false-positive rate, latency p50/p95/max and replay mismatches. Every guard response and audit-log line carries `latency_ms`.
