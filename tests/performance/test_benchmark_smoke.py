"""Performance smoke: bounded batch processing completes and never loses items.
(Full 100k measurements come from scripts/run_benchmark.py, not from pytest.)"""

import pytest

pytestmark = pytest.mark.asyncio(loop_scope="session")

from benchmark.runner import run_benchmark


async def test_benchmark_small_run_is_complete_and_accurate():
    report = await run_benchmark(n=600, batch_sizes=[100], concurrency_levels=[8], modes=["sequential", "concurrent"])
    for config in report["configurations"]:
        assert config["completed"] + config["failed"] == 600
        assert config["failed"] == 0
        assert config["p50_ms"] <= config["p95_ms"] <= config["p99_ms"]
    assert report["detection"]["recall"] == 1.0
