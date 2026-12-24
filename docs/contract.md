# Shared Contract — Day 1

All offsets are zero-based character offsets into the original input string; `start` is inclusive and `end` is exclusive. Never log raw message text or raw identifiers.

## Finding
A finding has:
- `type`: `aadhaar` | `pan` | `card` | `credential`
- `start`: integer
- `end`: integer
- `checksum_ok`: boolean or null
- `cue`: string or null
- `confidence`: float in [0, 1]

## Detector
Member 1 owns `detect(text: str) -> list[Finding]`. Input is the original message; output is a list of findings. Day-1 implementation is an empty stub while checksum and PAN primitives are independently tested.

## Session buffer
Member 3 owns `SessionBuffer.add(session_id, text) -> list[Finding]`. It stores bounded, short-lived fragments per session, joins split candidates, and clears sensitive history after a decision. Initial configuration: at most 5 fragments and approximately 2-minute TTL. It must never write raw fragments to logs.

## Guard service
`guard(session_id, text) -> {action, masked, findings, rule_version, reason, history_masked, latency_ms}`.
`history_masked` is the last five masked turns of the session, including the current one; downstream chatbots must use only `masked` and `history_masked`.
Request limits: `session_id` 1-64 characters, `text` 1-2000 characters. A request that breaks them gets `422 {"detail": "invalid request"}`; the reply never echoes the input.
Audit hashing key: `GUARD_HMAC_KEY` (legacy name `GUARD_LOG_KEY`). If it is not set, a random per-run key is used and a warning is logged.
Allowed actions: `allow`, `mask`, `escalate`. The Day-1 API is a stub and returns `allow` until the decision engine is implemented.

## Benchmark row
CSV columns, in order: `id, turns, language, label, id_type, category, pair_id, split`.
- `turns`: JSON-encoded list of message strings.
- `label`: `leak` or `safe`.
- `pair_id`: shared by a leak and its safe twin.
- `split`: `dev` for this initial seed set. A future held-out test split must be frozen and must not be used to tune the detector.

## Initial decision table (starting policy; refine only on dev data)
| Situation | Expected action |
|---|---|
| Valid identifier plus clear disclosure/sharing cue | mask |
| Invalid checksum candidate | allow, subject to other findings |
| Invalid PAN structure | allow, subject to other findings |
| Only last four digits | allow |
| Ordinary transaction/reference number without sensitive context | allow |
| Discussion of PAN/Aadhaar without an identifier | allow |
| OTP/CVV/PIN disclosure | escalate; never echo the credential |
| Split identifier completed across turns | mask once enough fragments arrive |
| No sensitive candidate | allow |

Known limitation: the first fragment of a split identifier has already been forwarded when the second arrives, so history rewriting cannot recall it. A possible mitigation (holding a message that ends in a partial identifier next to a cue) is not implemented.

A checksum is not proof of identity or ownership. PAN has no checksum: use structure and nearby context. A split identifier may only be recognised after enough fragments arrive; document this limitation and rebuild masked history on later turns.

## Working agreement
- Feature branches + pull requests; one reviewer; no direct pushes to main.
- CI must pass (pytest + Ruff) before merge.
- Member 2 owns benchmark generation/evaluation and freezes the eventual test split.
- Detector tuning is restricted to development data.
