# SentinelTrace: AI Voice Agent Safety & Invariant Verification

**Yubi Engineering Campus Challenge · Problem 4**

SentinelTrace continuously audits AI voice-agent conversations against compliance policy, at a design scale of 100,000 calls a day. A **deterministic** rule engine checks each call for:
- PII exposure
- unauthorized financial promises
- missing mandatory disclosures
- consent violations
- failures to escalate fraud, human-handoff requests or security emergencies

Every finding carries masked evidence, a severity, a policy version and a transparent risk score.
> Input is structured transcript text. Speech recognition and live calling are out of scope.

## One-command execution
```bash
make run                 # creates .venv, installs exact-pinned deps, runs the full sample evaluation
# or, fully containerised:
docker build -t sentinel-trace . && docker run --rm sentinel-trace
```
This runs end to end in **about 10 seconds**, well under the 3-minute limit, with **no external services**: when `MONGO_URL` is unset, the backend uses an in-memory MongoDB emulation that still enforces unique indexes. It performs these steps:
1. Seeds 10 versioned policies and audits 32 synthetic calls.
2. Audits 4 sample calls and prints violations with masked evidence.
3. Runs invariants **I1–I12**.
4. Runs **18 adversarial scenarios**.
5. Scores the **out-of-sample held-out set**: 30 hand-written calls the engine was never tuned on.
6. Runs a **5,000-call benchmark**.

## Architectural execution flow
```mermaid
flowchart LR
  T[Transcript JSON] --> N[normalize<br/>zero-width strip, whitespace, speaker aliases]
  N --> V[validate<br/>structured errors, I9]
  V --> D{enabled policies only, I5}
  D --> P1[PII] & P2[financial promise] & P3[disclosure] & P4[consent] & P5[escalation] & P6[custom rule]
  P1 & P2 & P3 & P4 & P5 & P6 --> X[dedupe] --> S[score = min 100, sum of weights] --> E[masked evidence, I2] --> R[AuditResult<br/>policy versions, I11]
  R --> DB[(MongoDB / in-memory<br/>unique call_id, I8)] --> API[FastAPI /api] --> UI[React dashboard]
```
The engine (`src/backend/engine`) is pure and has no database or network imports. The API, CLI scripts and tests all run the same code.

## Repository layout
```
src/backend/engine/       types, normalization, validation, evidence, scoring, policies, audit, batch, mutation,
                          detectors/{pii, financial_promises, disclosures, consent, escalation, rules}
src/backend/invariants/   I1–I12 executable checks         src/backend/adversarial/  18 scenarios
src/backend/evaluation/   held-out set + metrics            src/backend/benchmark/    seeded generator + runner
src/backend/{services,routers,models,lib}/                  persistence + FastAPI
src/backend/scripts/      run_demo · run_benchmark · generate_dataset
src/backend/benchmark_reports/   JSON from a real 100,000-call run
src/frontend/             React 19 + Vite + TS + Tailwind + Recharts dashboard (6 pages)
tests/                    unit · integration · invariants · adversarial · evaluation · performance
supabase/                 reference Postgres schema, RLS (admin/auditor/viewer) and seed (not executed)
```

## Commands
| Command | Purpose |
|---|---|
| `make test` | all automated suites, in-process (64 tests) |
| `make test-invariants` / `make test-adversarial` / `make test-eval` | individual lanes |
| `make benchmark` | 10,000 calls: sequential vs bounded threads vs process pool |
| `make benchmark-full` | 100,000 calls, writes `src/backend/benchmark_reports/*.json` |
| `make api` then `make dashboard` | API on :8001 + dashboard on :3000 (Node 20+, yarn) |
| `make lint` | flake8 |

**Runtime:** Python 3.11. Dependencies are an exact-pinned lock in `requirements.txt` (full transitive closure, installed with `--no-deps` and then checked with `pip check`). The frontend is pinned by `yarn.lock`. To use a real MongoDB, copy `.env.example` to `src/backend/.env`.

## Dashboard pages
- **Overview:** KPIs, violation distribution, compliance trend.
- **Call Audit Explorer:** search plus date, severity, category and compliance filters; the inspector shows the masked transcript with highlighted evidence spans and the score arithmetic.
- **Policy Management:** CRUD, enable/disable, validated rule JSON, version history.
- **Invariant Test Lab:** runs the real suites.
- **Policy Mutation Lab:** reruns the engine on original and mutated transcripts and shows the diff.
- **Performance Lab:** real benchmarks only, never placeholder numbers.

## Key design decisions
- **Deterministic rules** for compliance gates: reproducible (I3), explainable and sub-millisecond.
- **Policies are data:** versioned JSON rules. Every audit stores the policy versions it used, so history never changes silently (I11).
- **Length-preserving masking:** PII is masked before any evidence object is built, and the offsets stay valid for highlighting.
- **Risk score:** critical = 40, high = 25, medium = 12, low = 5; summed after deduplication and capped at 100. This is a **heuristic, not a calibrated probability**.
- **Bounded concurrency:** a semaphore limits in-flight work, and each batch returns exactly one result per input (I10).

## Known limitations
Pattern-based detection misses paraphrases outside its vocabulary. The held-out recall is 0.76; the misses are listed in SUBMISSION.md. It is also English-only and relies on correct speaker labels. Authentication is not implemented: the role model exists only in `supabase/` RLS. Benchmark throughput is local engine throughput and excludes persistence.
