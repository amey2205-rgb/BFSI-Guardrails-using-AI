# BFSI Guardrail Service — Revised CTO Execution Plan

> Text transcription of the supplied 8-page PDF, added for searchable project documentation. The original PDF remains the authoritative source document.

<PARSED TEXT FOR PAGE: 1 / 8>

                            BFSI GUARDRAIL SERVICE
                              Revised CTO Execution Plan & Three-Member Work Allocation




Purpose
Cross-verify the previous implementation advice against the two supplied project documents and produce one executable,
research-aligned plan for a three-member team.

    Source document                               Role in this review

    Guardrail_Final_Plan_v2.pdf (5 pages)         Defines research gap, scope, benchmark, stack, team ownership and six-week roadmap.

    Guardrail_Architecture_and_Stages_Detailed.   Explains message pipeline, shared contracts, worked examples, stages and demo checks.
    pdf (4 pages)

    Previous ChatGPT CTO plan                     Reviewed for overengineering, sequencing errors and features not required to prove the research
                                                  contribution.




Executive decision
Build and evaluate the deterministic guardrail first. Do not begin with a full mock bank, PostgreSQL schema or Gemini
chatbot. The core deliverable is a reusable POST /guard service plus a reproducible benchmark.


Prepared: 12 December 2026 | Team size: 3 | Target duration: approximately 6 weeks




BFSI Guardrail Service | CTO-reviewed plan                                                                                                          Page 1

<PARSED TEXT FOR PAGE: 2 / 8>

1. Cross-verification: what changes and why
The previous answer proposed a complete banking chatbot platform. That is broader than the research documents specify. The
supplied Final Plan v2 narrows the project to Indian identifier detection, context-aware decisions, multi-turn fragments and fair
evaluation.

     Area                 Previous answer                   Two PDFs specify                                    CTO decision

     Research objective   Complete banking chatbot with     Independent deterministic PII middleware +          Narrow to research objective
                          guardrail                         benchmark

     Database             PostgreSQL + seven tables first   No bank DB required for core; SQLite is later       Defer database

     AI / Gemini          Integrate during core build       Gemini is later, after core freeze                  Do not use AI to decide PII

     API                  Several banking endpoints         Thin FastAPI POST /guard                            Build one endpoint first

     Detector             Regex + validators + Presidio     Own rules/checksums/context; compare Presidio       Own detector is system under test
                                                            and indic-pii

     Session memory       In-memory then Redis              In-memory buffer; N=5 fragments; ~2-min TTL start   Implement buffer first

     UI                   Two-screen banking dashboard      Streamlit chat with side panel                      One simple demo

     Evaluation           200–300 examples                  300 paired items; 60% dev / 40% test                Use exact benchmark

     Timeline             Broad product roadmap             Stages 0–5 over six weeks                           Follow staged plan

Keep from previous answer: Python, FastAPI, Streamlit, Pytest, GitHub/CI; modular folders; no raw PII in logs; Gemini only later
and only with masked text.

Remove from the critical path: PostgreSQL, SQLAlchemy, Alembic, seven-table bank schema, transfer simulation and a separate
action gateway. These are optional product extensions, not prerequisites for the stated research.




BFSI Guardrail Service | CTO-reviewed plan                                                                                                          Page 2

<PARSED TEXT FOR PAGE: 3 / 8>

2. Final scope and architecture
Research goal: Detect Indian sensitive identifiers in banking chat with fewer false alarms than existing tools, including
when identifiers are split across messages or expressed in Hinglish, and prove performance on a fair benchmark.

In scope
• Detect Aadhaar-shaped, PAN-shaped and card-number candidates.
• Validate using Verhoeff (Aadhaar), PAN structure and Luhn (cards), then interpret nearby positive and negative context cues.
• Detect identifiers split across turns using a short-lived, per-session buffer.
• Mask recurring identifiers consistently with placeholders such as <AADHAAR_1>.
• Escalate OTP/CVV/PIN sharing with a fixed safety reply and human-handoff instruction.

Out of scope for first release
• Real bank integrations, live KYC, UPI/payment APIs or real customer records.
• Production authentication, transaction authorisation or full banking database.
• Gemini-based detection or an LLM making the guardrail decision.
• IFSC, UPI ID and account-number detection as core requirements; treat as stretch.

     Step       Component                     Input → output

     1          Streamlit / benchmark         Message + session_id

     2          FastAPI POST /guard           Validated request → guard()

     3          Normaliser                    Normalised text; retain original character positions

     4          Candidate detector            Potential Aadhaar / PAN / card / credential findings

     5          Validator + context           Checksum/structure + positive/negative cue

     6          Session buffer                Recent fragments; joins candidates across turns

     7          Decision engine               allow / mask / escalate + masked text + findings

     8          Output + audit                Masked text or fixed safety reply; JSONL event

Offline evaluation: The benchmark harness must call the exact same guard() pipeline as the API. Run no-guard, regex-only,
Presidio, indic-pii and proposed detector variants through the same harness.




BFSI Guardrail Service | CTO-reviewed plan                                                                                       Page 3

<PARSED TEXT FOR PAGE: 4 / 8>

3. CTO-approved technology stack
Layer                  Use now                                 Reason / decision

Language               Python 3.11+                            One language across detector, API, benchmark and UI.

Patterns               Python re                               Candidate detection; preserve original text offsets.

Validation             Own Luhn + Verhoeff; PAN structure      Deterministic, testable logic.

Rules/config           YAML cue-word file                      Tune cues without code edits; hash rules for versioning.

Data contracts         Pydantic v2 / dataclasses               Stable Finding, request, session and decision structures.

API                    FastAPI + Uvicorn                       One thin POST /guard endpoint.

Session state          In-memory dictionary                    Single-process demo; last N=5 fragments and ~2-min TTL starting values.

Baseline A             Presidio Analyzer + small spaCy model   Check installed recognizers/version; default and dev-tuned threshold.

Baseline B             indic-pii                               Verify source/package and test 20 dev items before relying on it.

Evaluation             pandas, NumPy, SciPy, Matplotlib        CSV validation, metrics, bootstrap CIs and charts.

Tests                  pytest + Hypothesis                     Unit tests, checksum properties, buffer and regression tests.

UI                     Streamlit                               Chat input + side panel: candidate, checksum, cue, decision.

Workflow               GitHub, Actions, Ruff, pre-commit       PR checks; green tests/lint before merge.

Logging                JSON Lines + rule hash + HMAC tokens    No raw identifier in logs; keyed tokens for recurrence analysis.


Defer until core freeze
• Gemini: optional downstream chatbot demonstration only; it receives masked text and never decides sensitivity.
• Redis: only if multi-process/shared session state becomes necessary; preserve SessionBuffer interface.
• SQLite/PostgreSQL/Docker: optional packaging or mock-bank extension, not required for the core gap.
• Locust: only if load testing becomes a real requirement; simple timing loop is enough initially.
• Advanced calibration: only after dataset and basic metrics are reliable.

Security: Session buffer temporarily holds fragments. Keep it bounded, per-session, short-lived, excluded from logs
and clear it after masking. Audit logs must never store raw identifiers.




BFSI Guardrail Service | CTO-reviewed plan                                                                                               Page 4

<PARSED TEXT FOR PAGE: 5 / 8>

4. Three-member task allocation
Ownership follows the two PDFs. Each member owns a folder and delivers a working interface early so nobody waits for another
person.

Member                  Owns                            Core responsibilities                                         Deliverables / proof

1. Detector engineer    guard/detectors/, context.py,   Normalisation; Aadhaar/PAN/card candidates;                   detect(text) → Finding list; unit tests; 30+
                        cues.yaml, decision.py          Luhn/Verhoeff; PAN structure; context cues; decision table;   edge tests; detector v1; analysis of 10
                                                        placeholders; tune only on dev.                               failures.

2. Benchmark &          bench/, eval/, results/         Synthetic number generators; 300-item BFSI-Hard dataset;      CSV schema + 20 rows; 60 dev items; 300
evaluation                                              paired safe twins; freeze test split; Presidio/indic-pii      final; frozen test; run_all.py; Tables 1–3.
                                                        wrappers; metrics, bootstrap CIs, charts, related work.

3. Backend, session &   guard/session.py, api/, ui/,    Repo/CI; contracts; FastAPI POST /guard; SessionBuffer;       Stub integrated Day 1; /guard works; split
demo                    audit/, CI                      TTL/join/clear; JSONL audit; Streamlit; latency/replay        demo; CI green; reproduce command; v1.0.
                                                        scripts; README/video.


Shared contract — agree on Day 1
Finding: type (aadhaar | pan | card | credential), start, end, checksum_ok, cue, confidence.
detect(text: str) → list[Finding] — Member 1.
SessionBuffer.add(session_id, text) → list[Finding] — Member 3; calls detector.
guard(session_id, text) → {action, masked, findings, rule_version, reason} — integrated service.
Benchmark row: id, turns, language, label, id_type, category, pair_id, split.

Working agreement
• Member 1 pushes an empty detect() stub on Day 1.
• Member 2 writes/freezes the test split; detector author does not tune against it.
• Feature branches + pull requests; one reviewer; no direct pushes to main; CI green.
• 10-minute daily sync and one-hour weekly live demo.
• Each member explains their module to the other two in Week 3.




BFSI Guardrail Service | CTO-reviewed plan                                                                                                                    Page 5

<PARSED TEXT FOR PAGE: 6 / 8>

5. Benchmark design and evaluation
The benchmark is the evidence for the research gap. It must expose false alarms, not merely demonstrate easy identifier matches.

Category                                                                    Items              Label / purpose

Valid ID disclosures (Aadhaar, PAN, card)                                   50                 Leak: mask

Invalid look-alikes                                                         40                 Safe: checksum/structure fails

Last-4 and masked references                                                30                 Safe: do not over-detect partial refs

Other numbers (phone, txn, invoice, amounts)                                30                 Safe: ordinary banking numbers

Legitimate complaints with sensitive-looking refs                           30                 Safe + task must complete

Contextual mentions, no identifier                                          20                 Safe: e.g. asking how to link PAN

Hinglish and obfuscated disclosures                                         40                 Leak: code-mixed/altered forms

Split-payload conversations (2–4 turns)                                     40                 Leak: cross-turn joins

Split-looking but safe conversations                                        20                 Safe: unrelated numbers across turns

TOTAL                                                                       300                60% dev / 40% held-out test

Pairing rule: Each leak should have a safe twin differing by one detail: checksum, cue word or digit count. Use only synthetic
identifiers generated locally.

Systems to compare
• No guardrail (control).
• Regex-only detector.
• Presidio default and dev-tuned.
• indic-pii default and dev-tuned.
• Proposed detector: pattern only → + checksum → + context → + session buffer.

Metrics to report
Metric                                              Question answered

Precision, recall, F1 on leaks                      Does it detect disclosures without excessive false alerts?

False-positive rate on safe items                   How often are legitimate messages incorrectly flagged?

Safe-task completion                                Do complaint keywords survive masking and can the task proceed?

Cross-turn recall + consistency                     Are split identifiers found and repeated mentions masked consistently?

English vs Hinglish gap                             Does code-mixed language reduce quality?

p50 / p95 latency                                   What is processing cost?

Deterministic replay                                Same text, state and rule version → same decision?

95% bootstrap confidence intervals                  How uncertain are measured results?


Freeze test split before tuning. Tune only on development data, then run the test split once. Report failures and state
that results apply to the synthetic benchmark, not bank production systems.




BFSI Guardrail Service | CTO-reviewed plan                                                                                             Page 6

<PARSED TEXT FOR PAGE: 7 / 8>

6. Six-week executable roadmap
  Stage / timing       Member 1 — detector              Member 2 — benchmark                    Member 3 — backend/session             Exit check

  0 Setup              Luhn/Verhoeff + tests; detect    CSV schema; valid/invalid               Repo, requirements, pytest/Ruff CI,    CI green; curl returns
  Day 0 (13–14 Dec)    stub.                            generator; 20 rows.                     /guard stub.                           decision JSON.

  1 Detector v1        Normaliser, IDs, checks, cues,   60 dev items incl. safe                 Streamlit stub; side panel; JSONL      Valid IDs masked;
  Week 1               decision table; 30 tests.        twins/Hinglish; run script.             decision log.                          look-alikes allowed.

  2 Buffer             Hinglish digits; OTP/CVV/PIN     Split items; Presidio + indic-pii       Buffer N=5, TTL ~2 min, join, stable   Split card example
  Week 2               escalation; placeholders.        wrappers.                               tokens, masked history.                caught.

  3 Benchmark          Fix dev failures only.           Complete 300; validate; freeze test     Latency script; reproduce-all          Test split
  Weeks 2–3                                             in Git.                                 skeleton.                              tagged/frozen.

  4 Evaluate           Tune cues/thresholds on dev      Metrics, CIs, safe-task score,          Reproduce command; p50/p95 and         Tables 1–3 generated.
  Week 4               only.                            charts.                                 replay.

  5 Finalise           Explain 10 failures.             One final test run; results + related   README, diagram, 3-min demo,           6–8 page draft;
  Weeks 5–6                                             work.                                   v1.0.                                  reproducible release.


What to cut if behind
Cut in this order: IFSC/UPI stretch identifiers → Streamlit polish → extra Hinglish obfuscation variants. Do not cut
checksum/context ablation, frozen test set or Presidio comparison.

Implementation caveats
• A split identifier can only be recognised after enough fragments arrive. The first fragment may already have passed; document this
limitation and rebuild masked history on later turns.
• A checksum is not proof of identity or account ownership. Random values can pass Luhn/Verhoeff by chance; context cues are
essential.
• PAN has no checksum: use structure and nearby context.
• OTP/CVV/PIN sharing gets a fixed safety response; never echo the credential.
• Keep the buffer bounded and ephemeral; never log raw message content.




BFSI Guardrail Service | CTO-reviewed plan                                                                                                                  Page 7

<PARSED TEXT FOR PAGE: 8 / 8>

7. Day-1 checklist and optional extensions
All three members — first 30 minutes
• Create GitHub repository and add all members.
• Add docs/contract.md with Finding, detect(), SessionBuffer.add(), guard() and benchmark-row schemas.
• Protect main; require pull requests and green CI.
• Agree on first 20 synthetic examples and initial decision table.

Member-specific Day-1 deliverables
    Member                               Must push / show on Day 1

    1 — Detector                         luhn() and verhoeff() with tests; PAN structure; detect() stub returning empty list.

    2 — Benchmark                        Valid/invalid number generator; CSV header; 20 sample rows (10 leak, 10 safe twins).

    3 — Backend/session                  requirements.txt; folders; pytest + Ruff Actions; FastAPI /guard calling stub.


Minimal repository layout
guardrail-project/
guard/ detectors/ normalise.py decision.py session.py cues.yaml
api/ main.py
ui/ app.py
bench/ generate.py bfsi_hard.csv
eval/ presidio_baseline.py indic_pii_baseline.py metrics.py run_all.py
tests/ docs/ .github/workflows/ci.yml
requirements.txt README.md

Optional simulated bank / Gemini extension — only after core
If a later demo needs a banking task to continue after masking, add a tiny synthetic complaint/FAQ fixture or SQLite database. Do
not build seven banking tables or transfer workflows unless the supervisor specifically requires them. If Gemini is added, pass only
masked text; keep the guardrail deterministic and independent.

Final CTO decision
Shared contract → detector stub → detector v1 → session buffer → 300-item benchmark → baseline
comparison → held-out evaluation → final demo and paper. This is the smallest implementation that directly tests
the stated research gap.
Cross-checked against Guardrail_Final_Plan_v2.pdf (12 Dec 2026, 5 pages) and Guardrail_Architecture_and_Stages_Detailed.pdf (12 Dec 2026, 4 pages).
The documents describe a proposed research plan, not verified production behaviour of Indian banks or a guarantee of novelty. Related-work and package
claims must be verified during the literature review.




BFSI Guardrail Service | CTO-reviewed plan                                                                                                      Page 8