**Submission Header:** Problem 4 – AI Voice Agent Safety & Invariant Verification
**Candidate Name:** T Parmita
**Institution & Roll Identifier:** CEG, Anna University | 2023103537
**GitHub Repository Link:** https://github.com/parmitat/voice-assistant
**Target Commit Hash:** [FILL_AFTER_PUSH — 7-40 character SHA]

## 1. Problem Definition
A voice-agent fleet handles 100,000 financial calls a day. Each transcript must be audited for PII exposure, unauthorized financial promises, missing disclosures, consent violations and missed escalations. Results must be reproducible, explainable and display-safe, and every call must end in a distinguishable outcome.

## 2. Solution Approach with Use Case
1. An auditor submits a loan call in which the agent says "your loan approval is guaranteed" and omits the APR disclosure.
2. The engine returns POL-FIN-001 (critical, +40) and POL-DISC-001 (high, +25), giving a score of 65 ("high"). The evidence is masked and localised to the turn and character offsets.
3. The auditor opens the call, sees the highlighted spans and the score arithmetic, then tests a counterfactual in the Mutation Lab.
4. Resubmitting the same call_id returns the stored audit instead of creating a duplicate.

**Trade-off:** deterministic rules instead of an ML classifier. This gives reproducibility (I3) and defensible explanations at the cost of recall on unseen phrasing, which is measured below.

## 3. User Interface Design
Six React pages: Overview (KPIs, trends), Call Audit Explorer (filters, evidence-highlighting inspector), Policy Management (rule JSON, versions), Invariant Test Lab, Mutation Lab (original vs mutated diff) and Performance Lab (measured only).

## 4. System Architecture & Technical Approach
- **Formulation:** for transcript T and enabled policies P, V = dedupe(⋃ detectₚ(T)) and score = min(100, Σ w(sev)), with weights 40/25/12/5.
- **Pipeline:** normalization (zero-width, whitespace, speaker aliases) → category-dispatched compiled-regex detectors with negation, conditional and specialisation exclusions → length-preserving masking → AuditResult with per-policy versions and a policy-set hash.
- **Runtime:** batches use an asyncio semaphore with threads, plus a ProcessPoolExecutor. FastAPI and Pydantic at the boundary; MongoDB unique indexes, or an in-memory emulation for zero-infrastructure runs.

## 5. Invariants, Concurrency & Edge Conditions
All of I1–I12 are executable tests, for example:
- **I8:** no duplicate audits for the same call_id (unique index).
- **I10:** one output per batch input.
- **I11:** stored audits keep their policy versions.
- **I12:** a failed audit is never reported as compliant.
- **I5:** disabled policies are never evaluated.

Eighteen adversarial scenarios cover detection and correct non-detection: null or empty input, 600+ turns, unicode and whitespace evasion, broken regex policies, duplicates, 25 concurrent audits, consent refusal, unescalated fraud, negated guarantees and customer-quoted guarantees. In total, 64 tests.

## 6. Empirical Benchmarks & Performance Metrics
**Environment:** 16-vCPU Linux container, Python 3.11, seed 42, about 11 turns per call, 10 policies. Persistence is excluded.

| 100,000 calls | Throughput | p50 | p95 | p99 |
|---|---|---|---|---|
| Sequential | 2,889 calls/s | 0.31 ms | 0.35 ms | 0.40 ms |
| Bounded threads (16) | 2,276 calls/s | 0.33 ms | 0.39 ms | 0.45 ms |
| Processes (16) | 4,235 calls/s | 0.31 ms | 0.43 ms | 84 ms (cold start) |

- **Failures:** zero across all runs.
- **Profiling:** lazy, prefiltered PII masking doubled sequential throughput (from 1,470 calls/s) with identical outputs.
- **Synthetic data:** precision and recall of 1.0, which is in-distribution only.
- **Out-of-sample:** 30 hand-written calls, labelled before any run and never tuned against. Precision 0.94, recall 0.76, false-positive rate 0.004.
  - **Missed:** "zero chance of rejection" and "risk-free investment" (dropped by the financial-context filter), "ROI stays locked", a spoken-form email, an indirect "you will surely get the loan".
  - **False positive:** "nobody can guarantee", because the negation list lacks "nobody".

## 7. Trade-Off Analysis & Scalability Limits
- Regex rules trade recall for determinism and latency.
- Threads lose to the GIL. Processes gain only 1.5× because pickling results back dominates.
- Raw transcripts are stored for re-audit; every display path masks them.
- **At 10× scale:** the bottlenecks are single-writer persistence (3–4 round trips per audit) and serialization. The remedy is a durable queue feeding stateless horizontal workers that return compact results, with bulk writes into partitioned storage.
- **Next:** a contextual classifier as a second opinion behind the deterministic gates, and human review.

## 8. AI Assistance Audit Log
- **Tool:** the Emergent AI agent (code generation, tests, documentation). Every output was verified by execution.
- **Flawed logic:** the Mutation Lab's `disable_policy` was applied to both the original and the mutated audit, so the risk delta was always 0.
  - *Diagnosis:* a curl smoke test expected −40 and received 0.
  - *Fix:* the original run now uses the full policy set.
  - *Verification:* an integration test asserts that POL-FIN-001 is "resolved".
- **Second bug:** the benchmark computed precision and recall from only the last chunk; it now aggregates all results.
