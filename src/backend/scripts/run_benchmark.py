"""CLI benchmark runner — supports the full 100,000-call scale.

Usage (from /app/backend):
    python scripts/run_benchmark.py --n 100000 --seed 42
    python scripts/run_benchmark.py --n 20000 --modes sequential --batch-sizes 1000

Writes a JSON report into benchmark_reports/ and prints a summary table.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # backend root

import argparse
import asyncio
import json
import time
from pathlib import Path

from benchmark.runner import run_benchmark


def main() -> None:
    parser = argparse.ArgumentParser(description="SentinelTrace benchmark runner")
    parser.add_argument("--n", type=int, default=100_000, help="number of synthetic calls")
    parser.add_argument("--seed", type=int, default=42, help="dataset random seed (reproducible)")
    parser.add_argument("--modes", nargs="*", default=["sequential", "concurrent", "multiprocess"],
                        choices=["sequential", "concurrent", "multiprocess"])
    parser.add_argument("--batch-sizes", type=int, nargs="*", default=[5000])
    parser.add_argument("--concurrency", type=int, nargs="*", default=[16])
    parser.add_argument("--length-profile", default="medium",
                        choices=["short", "medium", "long", "mixed"])
    parser.add_argument("--out", default="benchmark_reports")
    parser.add_argument("--persist", action="store_true",
                        help="also store the report in benchmark_runs (shows in the Performance Lab history)")
    args = parser.parse_args()

    print(f"Generating {args.n:,} synthetic calls (seed={args.seed})...")
    report = asyncio.run(run_benchmark(
        n=args.n,
        seed=args.seed,
        batch_sizes=args.batch_sizes,
        concurrency_levels=args.concurrency,
        modes=args.modes,
        length_profile=args.length_profile,
    ))

    out_dir = Path(__file__).resolve().parent.parent / args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"benchmark_{args.n}_{args.seed}_{int(time.time())}.json"
    path.write_text(json.dumps(report, indent=2))

    print(f"\n{'mode':<12}{'batch':>8}{'conc':>6}{'throughput':>14}{'p50':>10}{'p95':>10}{'p99':>10}{'failed':>8}")
    for config in report["configurations"]:
        print(f"{config['mode']:<12}{config['batch_size']:>8}{config['concurrency']:>6}"
              f"{config['throughput_cps']:>12,.0f}/s{config['p50_ms']:>8.2f}ms{config['p95_ms']:>8.2f}ms"
              f"{config['p99_ms']:>8.2f}ms{config['failed']:>8}")
    detection = report["detection"]
    print(f"\ndetection vs ground truth: tp={detection['tp']:,} fp={detection['fp']:,} "
          f"fn={detection['fn']:,} precision={detection['precision']} recall={detection['recall']} "
          f"fpr={detection['fpr']} fnr={detection['fnr']}")
    print(f"report written to {path}")

    if args.persist:
        import os
        import uuid

        from pymongo import MongoClient

        import lib.db  # noqa: F401  (loads backend/.env)

        with MongoClient(os.environ["MONGO_URL"]) as client:
            client[os.environ["DB_NAME"]].benchmark_runs.insert_one({"id": str(uuid.uuid4()), **report})
        print("report persisted to benchmark_runs")


if __name__ == "__main__":
    main()
