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
Run `python -m bench.generate` to regenerate the 20-row Day-1 seed at `bench/bfsi_seed_20.csv` (the frozen benchmark is `bench/bfsi_hard.csv`).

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

## Configuration
- `GUARD_HMAC_KEY`: key for hashing session ids in the audit log. Set it for stable hashes and for replay runs; if unset, a random per-run key is used.
- `GUARD_LOG`: audit log path (default `logs/decisions.jsonl`). `GUARD_API`: API address used by the UI.
- Requests: `session_id` up to 64 characters, `text` 1-2000 characters; bad requests get `422 {"detail": "invalid request"}`.

## Cues
Context cue lists (positive, negative, credential keywords, window sizes) live in `guard/cues.yaml` and are loaded by `guard/detectors/rules.py`; editing the file changes detection and the rule version. Tune on development data only.

## Limitations
- Split identifiers are recognised only once enough fragments have arrived, so the first fragment has already passed through. History rewriting (`history_masked`) protects later turns, not what was already forwarded.
- The fragment buffer joins digit splits only, not letters (PAN), and lives in memory in one process.
- Checksum-valid does not mean real or active; about 1 in 10 random 12-digit numbers pass Verhoeff, so context cues carry the false-positive filtering.
- Synthetic data only; this is a prototype, not a certified security product.
