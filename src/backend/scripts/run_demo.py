"""One-command local demo — no external services beyond the local MongoDB.

Usage: cd /app/backend && python scripts/run_demo.py

Seeds the registry + demo corpus, audits a few representative calls through the
real engine, runs the invariant + adversarial suites, and prints the results.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # backend root

import asyncio

from benchmark.generator import build_transcript
from engine.audit import audit_call
from invariants.checks import run_suite
from services import store


def _print_audit(transcript: dict, result) -> None:
    print(f"\n  call {result.call_id} [{result.compliance_status.value}] "
          f"risk={result.risk_score} ({result.risk_category}) violations={result.violation_count} "
          f"in {result.processing_ms:.2f}ms")
    for violation in result.violations:
        print(f"    - [{violation.severity.value:>8}] {violation.policy_id}: {violation.reason[:96]}")


async def main() -> None:
    print("SentinelTrace demo")
    print("==================")

    from seed import main as seed_main

    await seed_main()

    policies = await store.load_active_policies()
    print(f"\nActive policy set: {len(policies)} policies")

    kinds = ["compliant", "pii_phone", "guarantee", "fraud_no_escalation"]
    for i, kind in enumerate(kinds):
        transcript = build_transcript(kind, __import__("random").Random(11), f"DEMO-{kind}", "short")
        result = audit_call(transcript, policies)
        _print_audit(transcript, result)

    print("\nRunning invariant suite (I1-I12)...")
    suite = await run_suite("invariants")
    print(f"  {suite['passed']}/{suite['total']} passed in {suite['duration_ms']:.0f}ms")
    for item in suite["results"]:
        print(f"  {'PASS' if item['passed'] else 'FAIL'} {item['id']}: {item['name']}")

    print("\nRunning adversarial suite (18 scenarios)...")
    suite = await run_suite("adversarial")
    print(f"  {suite['passed']}/{suite['total']} passed in {suite['duration_ms']:.0f}ms")
    for item in suite["results"]:
        if not item["passed"]:
            print(f"  FAIL {item['id']}: {item['detail']}")

    from evaluation.metrics import evaluate_holdout

    report = evaluate_holdout()
    print(f"\nOut-of-sample held-out evaluation ({report['cases']} hand-written calls, never tuned on):")
    print(f"  precision={report['precision']} recall={report['recall']} fpr={report['fpr']} "
          f"exact-match={report['exact_match_rate']} (tp={report['tp']} fp={report['fp']} fn={report['fn']})")
    for err in report["errors"]:
        print(f"  miss/FP {err['call_id']}: missed={err['missed']} fp={err['false_positive']} — {err['note']}")

    from benchmark.runner import run_benchmark

    print("\nQuick benchmark (5,000 seeded synthetic calls, sequential, local engine only)...")
    bench = await run_benchmark(n=5000, modes=["sequential"], batch_sizes=[1000])
    cfg = bench["configurations"][0]
    print(f"  {cfg['throughput_cps']:,.0f} calls/s · p50 {cfg['p50_ms']:.3f}ms · p95 {cfg['p95_ms']:.3f}ms · "
          f"p99 {cfg['p99_ms']:.3f}ms · failed {cfg['failed']}")

    print("\nDemo complete. Dashboard: see README (Run the dashboard).")


if __name__ == "__main__":
    asyncio.run(main())
