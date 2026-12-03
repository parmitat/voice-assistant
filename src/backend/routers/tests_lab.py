"""Invariant Test Lab endpoints — runs the REAL invariant and adversarial
suites in-process and persists every run."""

from fastapi import APIRouter, HTTPException

from adversarial import scenarios as adversarial_scenarios
from invariants import checks as invariant_checks
from models.schemas import (
    SuiteHistoryResponse,
    SuiteResponse,
    TestCatalogResponse,
    TestRunRequest,
)
from services import store

router = APIRouter()

_SUITES = ("invariants", "adversarial", "all")


@router.get("/tests/catalog", response_model=TestCatalogResponse)
async def catalog():
    return {
        "invariants": invariant_checks.CATALOG,
        "adversarial": adversarial_scenarios.SCENARIOS,
    }


@router.post("/tests/run", response_model=SuiteResponse)
async def run_tests(payload: TestRunRequest):
    if payload.suite not in _SUITES:
        raise HTTPException(status_code=422, detail={
            "code": "invalid_suite", "message": f"suite must be one of {_SUITES}"})
    return await invariant_checks.run_suite(payload.suite)


@router.get("/tests/history", response_model=SuiteHistoryResponse)
async def test_history(limit: int = 10):
    return {"items": await store.list_test_runs(limit=min(limit, 50))}
