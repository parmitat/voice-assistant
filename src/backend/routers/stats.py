"""Dashboard aggregates + engine info."""

from fastapi import APIRouter

from adversarial import scenarios as adversarial_scenarios
from engine.policies import registry_version
from invariants import checks as invariant_checks
from models.schemas import EngineInfoResponse, StatsOverviewResponse
from services import store

router = APIRouter()


@router.get("/stats/overview", response_model=StatsOverviewResponse)
async def stats_overview():
    return await store.overview()


@router.get("/engine", response_model=EngineInfoResponse)
async def engine_info():
    return {
        "name": "SentinelTrace Audit Engine",
        "engine_version": "1.0.0",
        "registry_version": registry_version(),
        "invariant_count": len(invariant_checks.CATALOG),
        "adversarial_count": len(adversarial_scenarios.SCENARIOS),
    }
