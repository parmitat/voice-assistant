"""Benchmark runner — real executions only, nothing fabricated.

Runs the deterministic engine over a seeded synthetic dataset in several
configurations (sequential vs bounded-concurrent, several batch sizes) and
reports measured wall time, per-call latency percentiles, throughput, and
detection quality (precision / recall / FPR / FNR) against the generator's
ground truth.

NOTE: this measures LOCAL engine throughput. It deliberately excludes database
persistence — end-to-end persistence throughput is a different (lower) number
and the report carries that caveat in its `note` field.
"""

from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from typing import Any

from benchmark.generator import generate_dataset
from engine.audit import policy_set_hash
from engine.batch import process_batch, process_batch_multiprocess, process_batch_sequential
from engine.policies import default_registry, registry_version
from engine.types import AuditResult, ENGINE_VERSION, Policy
from lib.statsutil import percentile

_DEFAULT_BATCH_SIZES = [100]
_DEFAULT_CONCURRENCY = [16]


def _chunked(items: list[dict], size: int) -> list[list[dict]]:
    return [items[i:i + size] for i in range(0, len(items), max(1, size))]


def _detection_metrics(results: list[AuditResult], dataset: list[dict], n_policies: int) -> dict[str, Any]:
    """Confusion matrix over (call, policy) pairs vs generator ground truth."""
    tp = fp = fn = 0
    for result, truth in zip(results, dataset):
        detected = {v.policy_id for v in result.violations}
        expected = set(truth.get("ground_truth", []))
        tp += len(detected & expected)
        fp += len(detected - expected)
        fn += len(expected - detected)
    tn = len(results) * n_policies - tp - fp - fn
    precision = round(tp / (tp + fp), 4) if (tp + fp) else None
    recall = round(tp / (tp + fn), 4) if (tp + fn) else None
    fpr = round(fp / (fp + tn), 5) if (fp + tn) else None
    fnr = round(fn / (fn + tp), 5) if (fn + tp) else None
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": precision, "recall": recall, "fpr": fpr, "fnr": fnr}


async def run_benchmark(
    n: int = 2000,
    seed: int = 42,
    batch_sizes: list[int] | None = None,
    concurrency_levels: list[int] | None = None,
    modes: list[str] | None = None,
    length_profile: str = "medium",
) -> dict[str, Any]:
    """Execute the full benchmark matrix and return a serializable report.

    modes: sequential (baseline) | concurrent (bounded asyncio+threads; GIL-bound)
           | multiprocess (process pool; real CPU parallelism, `concurrency` = workers)
    """
    valid = ("sequential", "concurrent", "multiprocess")
    modes = [m for m in (modes or ["sequential", "concurrent"]) if m in valid] or ["sequential"]
    batch_sizes = batch_sizes or _DEFAULT_BATCH_SIZES
    concurrency_levels = concurrency_levels or _DEFAULT_CONCURRENCY

    started_at = datetime.now(timezone.utc).isoformat()
    t0 = time.perf_counter()

    dataset = generate_dataset(n, seed=seed, length_profile=length_profile)
    policies: list[Policy] = default_registry()
    psh = policy_set_hash(policies)

    configurations: list[dict[str, Any]] = []
    detection: dict[str, Any] | None = None

    for mode in modes:
        for batch_size in batch_sizes:
            concurrency_options = concurrency_levels if mode != "sequential" else [1]
            for concurrency in concurrency_options:
                latencies: list[float] = []
                completed = failed = 0
                all_results: list[AuditResult] = []
                wall_start = time.perf_counter()
                if mode == "multiprocess":
                    # Process pool off the event loop; batch_size = chunk per worker task.
                    report = await asyncio.to_thread(
                        process_batch_multiprocess, dataset, policies, concurrency, batch_size)
                    chunks_reports = [report]
                else:
                    chunks_reports = []
                    for chunk in _chunked(dataset, batch_size):
                        if mode == "sequential":
                            chunks_reports.append(process_batch_sequential(chunk, policies))
                        else:
                            chunks_reports.append(await process_batch(chunk, policies, concurrency=concurrency))
                for report in chunks_reports:
                    all_results.extend(report.results)
                    latencies.extend(r.processing_ms for r in report.results)
                    completed += report.completed
                    failed += report.failed
                wall_ms = (time.perf_counter() - wall_start) * 1000

                # Detection quality is computed once, from the first complete run.
                if detection is None and len(all_results) == len(dataset):
                    detection = _detection_metrics(all_results, dataset, len(policies))

                configurations.append({
                    "mode": mode,
                    "batch_size": batch_size,
                    "concurrency": concurrency,
                    "total": len(dataset),
                    "completed": completed,
                    "failed": failed,
                    "wall_ms": round(wall_ms, 1),
                    "throughput_cps": round(len(dataset) / (wall_ms / 1000), 1) if wall_ms else 0.0,
                    "avg_ms": round(sum(latencies) / len(latencies), 3) if latencies else 0.0,
                    "p50_ms": round(percentile(latencies, 50), 3),
                    "p95_ms": round(percentile(latencies, 95), 3),
                    "p99_ms": round(percentile(latencies, 99), 3),
                })

    if detection is None:
        detection = _detection_metrics([], [], len(policies))

    return {
        "started_at": started_at,
        "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
        "params": {
            "n": n,
            "seed": seed,
            "batch_sizes": batch_sizes,
            "concurrency_levels": concurrency_levels,
            "modes": modes,
            "length_profile": length_profile,
        },
        "configurations": configurations,
        "detection": detection,
        "policy_set_hash": psh,
        "registry_version": registry_version(),
        "engine_version": ENGINE_VERSION,
        "note": (
            "Measured on the local deterministic engine over seeded synthetic data. "
            "Latency percentiles are per-call engine timings; throughput is local "
            "processing throughput and EXCLUDES database persistence — end-to-end "
            "persistence throughput is lower. Scores are heuristic, not calibrated "
            "probabilities."
        ),
    }
