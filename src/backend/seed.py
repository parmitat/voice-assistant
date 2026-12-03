"""Seed the SentinelTrace policy registry and demo call corpus. Idempotent.

Run:  cd /app/backend && python seed.py
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from benchmark.generator import generate_dataset
from engine import DEFAULT_POLICIES
from lib.db import db, ensure_indexes
from services import store

SEED_CALLS = 32
SEED_SEED = 7


async def seed_policies() -> None:
    for policy in DEFAULT_POLICIES():
        if await db.policies.find_one({"policy_id": policy.policy_id}) is None:
            await store.create_policy(policy.model_dump())
            print(f"  + policy {policy.policy_id} (v{policy.version})")
    print(f"  = {await db.policies.count_documents({})} policies in registry")


async def seed_calls() -> None:
    if await db.calls.count_documents({}) > 0:
        print("  = demo calls already present, skipping (delete collection to reseed)")
        return
    dataset = generate_dataset(SEED_CALLS, seed=SEED_SEED, length_profile="medium")
    now = datetime.now(timezone.utc)
    for i, transcript in enumerate(dataset):
        transcript["call_id"] = f"DEMO-{i:03d}-{transcript['call_id']}"
        out = await store.submit_call(transcript)
        if out["duplicate"]:
            continue
        # Spread history over the last 14 days so the trend chart has shape.
        days_back = i % 14
        stamped = (now - timedelta(days=days_back, hours=i % 24)).isoformat()
        day = stamped[:10]
        await db.audit_results.update_one(
            {"call_id": transcript["call_id"]},
            {"$set": {"recorded_at": stamped, "recorded_day": day, "submitted_at": stamped}},
        )
        await db.violations.update_many(
            {"call_id": transcript["call_id"]},
            {"$set": {"recorded_at": stamped, "recorded_day": day}},
        )
    print(f"  + {SEED_CALLS} demo calls audited and persisted")


async def main() -> None:
    print("Seeding SentinelTrace...")
    await ensure_indexes()
    await seed_policies()
    await seed_calls()
    print("Done.")


if __name__ == "__main__":
    asyncio.run(main())
