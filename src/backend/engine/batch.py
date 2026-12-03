"""Batch processing with bounded concurrency.

Guarantees (invariant I10): the report's `results` list has exactly one entry
per input, in input order — a processing failure becomes a status="failed"
AuditResult, never a missing slot. Concurrency is bounded by a semaphore so a
large batch cannot exhaust memory or starve the event loop.

`audit_call` is CPU-bound and pure, so `asyncio.to_thread` keeps the API event
loop responsive during batch runs; raw per-core throughput is measured honestly
in the benchmark lab (the GIL limits thread-parallel speedup, which the
benchmark reports show rather than hide).
"""

from __future__ import annotations

import asyncio
import time
from typing import Any, Sequence

from engine.audit import audit_call_safe
from engine.types import AuditResult, AuditStatus, BatchReport, Policy


async def process_batch(
    transcripts: Sequence[Any],
    policies: Sequence[Policy],
    concurrency: int = 8,
    metadata: dict[str, Any] | None = None,
) -> BatchReport:
    if not transcripts:
        return BatchReport(results=[], total=0, completed=0, failed=0, duration_ms=0.0)

    semaphore = asyncio.Semaphore(max(1, concurrency))
    results: list[AuditResult | None] = [None] * len(transcripts)
    started = time.perf_counter()

    async def run_one(index: int, raw: Any) -> tuple[int, AuditResult]:
        async with semaphore:
            return index, await asyncio.to_thread(audit_call_safe, raw, policies, metadata)

    tasks = [asyncio.ensure_future(run_one(i, raw)) for i, raw in enumerate(transcripts)]
    for coro in asyncio.as_completed(tasks):
        index, result = await coro
        results[index] = result

    duration_ms = (time.perf_counter() - started) * 1000
    final = [r for r in results if r is not None]
    completed = sum(1 for r in final if r.status is AuditStatus.COMPLETED)
    return BatchReport(
        results=final,
        total=len(transcripts),
        completed=completed,
        failed=len(final) - completed,
        duration_ms=round(duration_ms, 3),
    )


def _audit_chunk(args: tuple[list[Any], list[dict]]) -> list[dict]:
    """Worker-process entry point (module-level so it is picklable)."""
    transcripts, policy_dicts = args
    policies = [Policy(**p) for p in policy_dicts]
    return [audit_call_safe(raw, policies).model_dump(mode="json") for raw in transcripts]


def process_batch_multiprocess(
    transcripts: Sequence[Any],
    policies: Sequence[Policy],
    workers: int = 4,
    chunk_size: int = 500,
) -> BatchReport:
    """True CPU parallelism across worker processes (sidesteps the GIL).
    Order is preserved chunk-by-chunk, so result[i] still maps to input[i] (I10).
    Measured wall time INCLUDES process start-up and pickling overhead."""
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor

    started = time.perf_counter()
    policy_dicts = [p.model_dump(mode="json") for p in policies]
    chunks = [list(transcripts[i:i + chunk_size]) for i in range(0, len(transcripts), max(1, chunk_size))]
    results: list[AuditResult] = []
    with ProcessPoolExecutor(max_workers=max(1, workers), mp_context=mp.get_context("spawn")) as pool:
        for chunk_results in pool.map(_audit_chunk, [(chunk, policy_dicts) for chunk in chunks]):
            results.extend(AuditResult(**r) for r in chunk_results)
    duration_ms = (time.perf_counter() - started) * 1000
    completed = sum(1 for r in results if r.status is AuditStatus.COMPLETED)
    return BatchReport(
        results=results,
        total=len(transcripts),
        completed=completed,
        failed=len(results) - completed,
        duration_ms=round(duration_ms, 3),
    )


def process_batch_sequential(
    transcripts: Sequence[Any],
    policies: Sequence[Policy],
    metadata: dict[str, Any] | None = None,
) -> BatchReport:
    """Straight sequential baseline used by the benchmark comparison."""
    started = time.perf_counter()
    results = [audit_call_safe(raw, policies, metadata) for raw in transcripts]
    duration_ms = (time.perf_counter() - started) * 1000
    completed = sum(1 for r in results if r.status is AuditStatus.COMPLETED)
    return BatchReport(
        results=results,
        total=len(results),
        completed=completed,
        failed=len(results) - completed,
        duration_ms=round(duration_ms, 3),
    )
