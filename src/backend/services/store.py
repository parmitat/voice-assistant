"""Application service layer — glues the pure engine to MongoDB.

Responsibilities:
- load the active policy set (falling back to the engine registry when the
  registry is unseeded),
- submit calls: audit + persist idempotently on call_id (invariant I8),
- query audits with filters, keeping historical audit documents immutable
  (invariant I11),
- dashboard aggregates,
- policy registry CRUD with version snapshots.

Standalone mongod has no multi-document transactions; idempotency is enforced
with unique indexes + duplicate-key backstops, and every write path is
single-document atomic. This is documented in README (Design decisions).
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from pymongo import DESCENDING
from pymongo.errors import DuplicateKeyError

from engine import DEFAULT_POLICIES, audit_call
from engine.evidence import mask_turns
from engine.policies import validate_policy_rule
from engine.types import Policy
from lib.db import db
from lib.dates import today_iso
from lib.statsutil import percentile

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def _uuid() -> str:
    return str(uuid.uuid4())


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clean(doc: dict) -> dict:
    doc = dict(doc)
    doc.pop("_id", None)
    return doc


def worst_severity(violations: list[dict]) -> Optional[str]:
    severities = [v["severity"] for v in violations if isinstance(v, dict) and "severity" in v]
    if not severities:
        return None
    return min(severities, key=lambda s: SEVERITY_ORDER.get(s, 99))


# ---------------------------------------------------------------- policies --

async def load_active_policies() -> list[Policy]:
    total = await db.policies.count_documents({})
    if total == 0:
        return DEFAULT_POLICIES()  # engine registry when unseeded
    docs = await db.policies.find({"enabled": True}, {"_id": 0}).to_list(1000)
    return [Policy(**doc) for doc in docs]


async def list_policies() -> list[Policy]:
    docs = await db.policies.find({}, {"_id": 0}).sort("policy_id", 1).to_list(1000)
    return [Policy(**doc) for doc in docs]


async def get_policy(policy_id: str) -> Optional[Policy]:
    doc = await db.policies.find_one({"policy_id": policy_id}, {"_id": 0})
    return Policy(**doc) if doc else None


async def create_policy(payload: dict) -> Policy:
    now = _now_iso()
    policy = Policy(**{**payload, "version": 1, "created_at": now, "updated_at": now})
    await db.policies.insert_one({"id": _uuid(), **policy.model_dump()})
    await db.policy_versions.insert_one({
        "id": _uuid(),
        "policy_id": policy.policy_id,
        "version": policy.version,
        "snapshot": policy.model_dump(),
        "reason": "created",
        "created_at": now,
    })
    return policy


async def update_policy(policy_id: str, patch: dict) -> Optional[Policy]:
    doc = await db.policies.find_one({"policy_id": policy_id})
    if not doc:
        return None
    current = Policy(**_clean(doc))
    changes = {k: v for k, v in patch.items() if v is not None}
    bump = any(k in changes for k in ("rule", "severity", "name", "description", "category"))
    version = current.version + 1 if bump else current.version
    updated = Policy(**{**current.model_dump(), **changes, "version": version, "updated_at": _now_iso()})
    await db.policies.replace_one({"policy_id": policy_id}, {"id": doc.get("id", _uuid()), **updated.model_dump()})
    if bump:
        await db.policy_versions.insert_one({
            "id": _uuid(),
            "policy_id": policy_id,
            "version": version,
            "snapshot": updated.model_dump(),
            "reason": "updated",
            "created_at": _now_iso(),
        })
    return updated


async def list_policy_versions(policy_id: str) -> list[dict]:
    docs = await db.policy_versions.find({"policy_id": policy_id}, {"_id": 0}) \
        .sort("version", DESCENDING).to_list(1000)
    return [_clean(d) for d in docs]


# ------------------------------------------------------------------- calls --

async def submit_call(
    transcript: dict,
    metadata: dict | None = None,
    policies: list[Policy] | None = None,
) -> dict:
    """Audit + persist one call. Idempotent on call_id (I8): a duplicate
    submission returns the existing audit and `duplicate=True`, creating
    nothing. Raises InputValidationError (I9) BEFORE any write on bad input."""
    active = policies if policies is not None else await load_active_policies()
    result = audit_call(transcript, active, metadata)  # raises on invalid input

    call_id = result.call_id
    existing = await db.audit_results.find_one({"call_id": call_id})
    if existing:
        return {"audit": _clean(existing), "duplicate": True}

    now = _now_iso()
    raw = transcript if isinstance(transcript, dict) else transcript.model_dump()
    agent_id = raw.get("agent_id") if isinstance(raw.get("agent_id"), str) else None
    product = raw.get("product") if isinstance(raw.get("product"), str) and raw.get("product") else "general"

    call_doc = {
        "id": _uuid(),
        "call_id": call_id,
        "transcript": raw,
        "metadata": metadata or {},
        "agent_id": agent_id,
        "product": product,
        "submitted_at": now,
    }
    audit_doc = {
        "id": _uuid(),
        **result.model_dump(),
        "agent_id": agent_id,
        "product": product,
        "max_severity": worst_severity(result.model_dump()["violations"]),
        "submitted_at": now,
        "recorded_day": today_iso(),
    }
    violation_docs = [
        {
            "id": _uuid(),
            "audit_id": audit_doc["id"],
            "call_id": call_id,
            "policy_name": v["policy_name"],
            "policy_version": v["policy_version"],
            "recorded_at": now,
            "recorded_day": today_iso(),
            **v,
        }
        for v in result.model_dump()["violations"]
    ]

    try:
        await db.calls.insert_one(call_doc)
    except DuplicateKeyError:
        existing = await db.audit_results.find_one({"call_id": call_id})
        if existing:
            return {"audit": _clean(existing), "duplicate": True}
        raise
    try:
        await db.audit_results.insert_one(audit_doc)
    except DuplicateKeyError:
        existing = await db.audit_results.find_one({"call_id": call_id})
        return {"audit": _clean(existing), "duplicate": True}
    if violation_docs:
        await db.violations.insert_many(violation_docs, ordered=False)
    return {"audit": _clean(audit_doc), "duplicate": False}


async def list_calls(
    query: str | None = None,
    severity: str | None = None,
    category: str | None = None,
    status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 20,
    skip: int = 0,
) -> tuple[list[dict], int]:
    q: dict[str, Any] = {}
    if query:
        escaped = re.escape(query)
        q["$or"] = [
            {"call_id": {"$regex": escaped, "$options": "i"}},
            {"agent_id": {"$regex": escaped, "$options": "i"}},
        ]
    if severity == "clean":
        q["max_severity"] = None
    elif severity:
        q["max_severity"] = severity
    if category:
        q["categories"] = category
    if status:
        q["compliance_status"] = status
    if date_from or date_to:
        date_range: dict[str, str] = {}
        if date_from:
            date_range["$gte"] = date_from
        if date_to:
            date_range["$lte"] = date_to
        q["recorded_day"] = date_range

    total = await db.audit_results.count_documents(q)
    cursor = db.audit_results.find(q, {"_id": 0}).sort("recorded_at", DESCENDING).skip(skip).limit(limit)
    items = [_clean(d) for d in await cursor.to_list(limit)]
    return items, total


async def get_call(call_id: str) -> Optional[dict]:
    """Full audit + display-safe (PII-masked) transcript turns."""
    audit = await db.audit_results.find_one({"call_id": call_id})
    if not audit:
        return None
    call = await db.calls.find_one({"call_id": call_id})
    turns: list[dict] = []
    submitted_at = None
    if call:
        submitted_at = call.get("submitted_at")
        raw_turns = call.get("transcript", {}).get("turns", [])
        from engine.normalization import normalize_text
        from engine.types import CallTurn

        # Evidence offsets refer to NORMALIZED text, so the display transcript
        # is normalized the same way before masking (I2: always masked).
        turns = [t.model_dump() for t in mask_turns([
            CallTurn(index=i, speaker=raw.get("speaker", "system"), text=normalize_text(str(raw.get("text", ""))))
            for i, raw in enumerate(raw_turns)
        ])]
    return {"audit": _clean(audit), "turns": turns, "submitted_at": submitted_at}


# ------------------------------------------------------------------- stats --

async def overview() -> dict:
    total = await db.audit_results.count_documents({})
    compliant = await db.audit_results.count_documents({"compliance_status": "compliant"})
    violations_total = await db.violations.count_documents({})
    critical_violations = await db.violations.count_documents({"severity": "critical"})
    compliance_rate = round(compliant / total * 100, 2) if total else 0.0

    latency_docs = await db.audit_results.find({}, {"processing_ms": 1, "_id": 0}) \
        .sort("recorded_at", DESCENDING).to_list(1000)
    latencies = [d["processing_ms"] for d in latency_docs if "processing_ms" in d]
    avg_ms = round(sum(latencies) / len(latencies), 3) if latencies else 0.0
    p95_ms = round(percentile(latencies, 95), 3)

    distribution = [
        {"category": row["_id"], "count": row["count"]}
        for row in await db.violations.aggregate([
            {"$group": {"_id": "$category", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]).to_list(100)
    ]
    severity_distribution = [
        {"severity": row["_id"], "count": row["count"]}
        for row in await db.violations.aggregate([
            {"$group": {"_id": "$severity", "count": {"$sum": 1}}},
        ]).to_list(10)
    ]
    trend_rows = await db.audit_results.aggregate([
        {"$group": {
            "_id": "$recorded_day",
            "total": {"$sum": 1},
            "compliant": {"$sum": {"$cond": [{"$eq": ["$compliance_status", "compliant"]}, 1, 0]}},
        }},
        {"$sort": {"_id": 1}},
    ]).to_list(30)
    trend = [
        {
            "date": row["_id"],
            "total": row["total"],
            "compliant": row["compliant"],
            "compliance_rate": round(row["compliant"] / row["total"] * 100, 2) if row["total"] else 0.0,
        }
        for row in trend_rows[-14:]
    ]

    recent, _ = await list_calls(limit=10, skip=0)
    return {
        "total_audits": total,
        "compliant": compliant,
        "non_compliant": total - compliant,
        "violations_total": violations_total,
        "critical_violations": critical_violations,
        "compliance_rate": compliance_rate,
        "avg_processing_ms": avg_ms,
        "p95_processing_ms": p95_ms,
        "distribution": distribution,
        "severity_distribution": severity_distribution,
        "trend": trend,
        "recent": recent,
    }


# ------------------------------------------------------- test / bench runs --

async def record_test_run(suite_doc: dict) -> dict:
    doc = {"id": _uuid(), **suite_doc}
    await db.test_runs.insert_one(doc)
    return _clean(doc)


async def list_test_runs(limit: int = 10) -> list[dict]:
    docs = await db.test_runs.find({}, {"_id": 0}).sort("started_at", DESCENDING).to_list(limit)
    return [_clean(d) for d in docs]


async def save_benchmark_run(report: dict) -> dict:
    doc = {"id": _uuid(), **report}
    await db.benchmark_runs.insert_one(doc)
    return _clean(doc)


async def list_benchmark_runs(limit: int = 10) -> list[dict]:
    docs = await db.benchmark_runs.find({}, {"_id": 0}).sort("started_at", DESCENDING).to_list(limit)
    return [_clean(d) for d in docs]


async def get_benchmark_run(run_id: str) -> Optional[dict]:
    doc = await db.benchmark_runs.find_one({"id": run_id}, {"_id": 0})
    return _clean(doc) if doc else None


__all__ = [
    "create_policy", "get_benchmark_run", "get_call", "get_policy", "list_benchmark_runs",
    "list_calls", "list_policies", "list_policy_versions", "list_test_runs", "load_active_policies",
    "overview", "record_test_run", "save_benchmark_run", "submit_call", "update_policy",
    "validate_policy_rule",
]
