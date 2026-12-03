"""Policy management endpoints — CRUD with version snapshots.

Rule configurations are validated against the engine's policy-rule schema
before persisting; invalid configurations are rejected with a structured 400.
"""

from fastapi import APIRouter, HTTPException

from engine.policies import validate_policy_rule
from models.schemas import (
    PolicyCreateRequest,
    PolicyListResponse,
    PolicyUpdateRequest,
    PolicyVersionResponse,
)
from services import store

router = APIRouter()


@router.get("/policies", response_model=PolicyListResponse)
async def list_policies():
    return {"items": await store.list_policies()}


@router.post("/policies", status_code=201)
async def create_policy(payload: PolicyCreateRequest):
    errors = validate_policy_rule(payload.category, payload.rule)
    if errors:
        raise HTTPException(status_code=400, detail={"code": "invalid_policy", "errors": errors})
    if await store.get_policy(payload.policy_id) is not None:
        raise HTTPException(status_code=409, detail={"code": "duplicate_policy",
                                                     "message": f"policy '{payload.policy_id}' already exists"})
    policy = await store.create_policy(payload.model_dump())
    return policy


@router.patch("/policies/{policy_id}")
async def update_policy(policy_id: str, payload: PolicyUpdateRequest):
    existing = await store.get_policy(policy_id)
    if existing is None:
        raise HTTPException(status_code=404, detail={"code": "not_found",
                                                     "message": f"policy '{policy_id}' not found"})
    patch = payload.model_dump(exclude_unset=True)
    merged_rule = patch.get("rule", existing.rule) or {}
    errors = validate_policy_rule(existing.category, merged_rule)
    if errors:
        raise HTTPException(status_code=400, detail={"code": "invalid_policy", "errors": errors})
    updated = await store.update_policy(policy_id, patch)
    return updated


@router.get("/policies/{policy_id}/versions", response_model=PolicyVersionResponse)
async def list_policy_versions(policy_id: str):
    if await store.get_policy(policy_id) is None:
        raise HTTPException(status_code=404, detail={"code": "not_found",
                                                     "message": f"policy '{policy_id}' not found"})
    return {"items": await store.list_policy_versions(policy_id)}
