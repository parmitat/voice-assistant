"""Performance Lab endpoints.

POST /benchmark/run executes a REAL benchmark (synthetic data, measured
latencies) and persists the report. To keep UI requests responsive the API
caps `n` at 25,000 — the full 100,000-call benchmark runs via
`python scripts/run_benchmark.py --n 100000` (same runner, same metrics).
"""

from fastapi import APIRouter, HTTPException, Query

from benchmark import runner
from models.schemas import BenchmarkHistoryResponse, BenchmarkRunRequest, BenchmarkRunResponse
from services import store

router = APIRouter()

MAX_API_N = 25_000


@router.post("/benchmark/run", response_model=BenchmarkRunResponse)
async def run_benchmark(payload: BenchmarkRunRequest):
    if payload.n > MAX_API_N:
        raise HTTPException(status_code=400, detail={
            "code": "n_too_large",
            "message": f"API benchmark cap is {MAX_API_N} calls; use scripts/run_benchmark.py "
                       f"for the full 100,000-call benchmark"})
    if payload.length_profile not in ("short", "medium", "long", "mixed"):
        raise HTTPException(status_code=422, detail={
            "code": "invalid_length_profile",
            "message": "length_profile must be short|medium|long|mixed"})
    report = await runner.run_benchmark(
        n=payload.n,
        seed=payload.seed,
        batch_sizes=sorted(set(payload.batch_sizes)),
        concurrency_levels=sorted(set(payload.concurrency_levels)),
        modes=payload.modes,
        length_profile=payload.length_profile,
    )
    return await store.save_benchmark_run(report)


@router.get("/benchmark/history", response_model=BenchmarkHistoryResponse)
async def history(limit: int = Query(default=10, ge=1, le=50)):
    return {"items": await store.list_benchmark_runs(limit=limit)}


@router.get("/benchmark/{run_id}", response_model=BenchmarkRunResponse)
async def get_run(run_id: str):
    run = await store.get_benchmark_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail={"code": "not_found",
                                                     "message": f"benchmark run '{run_id}' not found"})
    return run
