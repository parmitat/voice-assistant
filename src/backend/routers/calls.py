"""Call submission + audit explorer endpoints."""

from fastapi import APIRouter, HTTPException, Query

from engine.errors import EngineError, InputValidationError
from models.schemas import (
    CallDetailResponse,
    CallListResponse,
    CallSubmitRequest,
    CallSubmitResponse,
)
from services import store

router = APIRouter()


@router.post("/calls", response_model=CallSubmitResponse)
async def submit_call(payload: CallSubmitRequest):
    """Submit a transcript for auditing. Idempotent on call_id (I8): a repeat
    submission returns the existing audit with duplicate=true. Invalid input
    fails with a structured 422 (I9) and persists nothing."""
    try:
        out = await store.submit_call(payload.transcript, payload.metadata)
    except InputValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.payload())
    except EngineError as exc:
        raise HTTPException(status_code=500, detail={"code": "engine_error", "message": str(exc)})
    return {"audit": out["audit"], "duplicate": out["duplicate"]}


@router.get("/calls", response_model=CallListResponse)
async def list_calls(
    query: str | None = Query(default=None, description="search call_id / agent_id"),
    severity: str | None = Query(default=None, description="critical|high|medium|low|clean"),
    category: str | None = Query(default=None),
    status: str | None = Query(default=None, description="compliant|non_compliant"),
    date_from: str | None = Query(default=None, description="YYYY-MM-DD"),
    date_to: str | None = Query(default=None, description="YYYY-MM-DD"),
    limit: int = Query(default=20, ge=1, le=100),
    skip: int = Query(default=0, ge=0),
):
    items, total = await store.list_calls(
        query=query, severity=severity, category=category, status=status,
        date_from=date_from, date_to=date_to, limit=limit, skip=skip,
    )
    return {"items": items, "total": total}


@router.get("/calls/{call_id}", response_model=CallDetailResponse)
async def get_call(call_id: str):
    detail = await store.get_call(call_id)
    if detail is None:
        raise HTTPException(status_code=404, detail={"code": "not_found",
                                                     "message": f"no audit for call '{call_id}'"})
    return detail
