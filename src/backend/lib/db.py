"""Shared Mongo handle — import `client`/`db` from here (server.py, routers, seed.py)."""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING, IndexModel

load_dotenv(Path(__file__).parent.parent / ".env")

logger = logging.getLogger(__name__)

# Zero-infrastructure demo mode: with no MONGO_URL (or MONGO_URL="memory://"),
# an in-process MongoDB emulation is used so `docker run` / `make run` work
# without any external service. Unique indexes are still enforced, so the
# idempotency invariant (I8) holds in both modes. Data is NOT persisted.
mongo_url = os.environ.get("MONGO_URL", "memory://")
db_name = os.environ.get("DB_NAME", "sentinel_trace")
IN_MEMORY = mongo_url.startswith("memory://")
if IN_MEMORY:
    from mongomock_motor import AsyncMongoMockClient

    client = AsyncMongoMockClient()
    logger.warning("MONGO_URL not set — using in-memory database (demo mode, data is not persisted)")
else:
    client = AsyncIOMotorClient(mongo_url)
db = client[db_name]

# One entry per collection: every field a route filters, sorts, or dedupes on. Applied by ensure_indexes() at startup.
INDEXES: dict[str, list[IndexModel]] = {
    "status_checks": [IndexModel([("timestamp", DESCENDING)], name="timestamp_desc")],
    "calls": [
        IndexModel([("call_id", ASCENDING)], name="call_id", unique=True),
        IndexModel([("submitted_at", DESCENDING)], name="submitted_at_desc"),
    ],
    "audit_results": [
        IndexModel([("call_id", ASCENDING)], name="call_id", unique=True),
        IndexModel([("recorded_at", DESCENDING)], name="recorded_at_desc"),
        IndexModel([("compliance_status", ASCENDING)], name="compliance_status"),
        IndexModel([("max_severity", ASCENDING)], name="max_severity"),
        IndexModel([("recorded_day", DESCENDING)], name="recorded_day_desc"),
    ],
    "violations": [
        IndexModel([("call_id", ASCENDING)], name="call_id"),
        IndexModel([("category", ASCENDING)], name="category"),
        IndexModel([("severity", ASCENDING)], name="severity"),
        IndexModel([("recorded_at", DESCENDING)], name="recorded_at_desc"),
    ],
    "policies": [IndexModel([("policy_id", ASCENDING)], name="policy_id", unique=True)],
    "policy_versions": [
        IndexModel([("policy_id", ASCENDING), ("version", DESCENDING)], name="policy_version", unique=True),
    ],
    "test_runs": [IndexModel([("started_at", DESCENDING)], name="started_at_desc")],
    "benchmark_runs": [IndexModel([("started_at", DESCENDING)], name="started_at_desc")],
}


async def ensure_indexes() -> None:
    for collection, models in INDEXES.items():
        for model in models:  # one at a time so a bad spec skips only itself
            try:
                await db[collection].create_indexes([model])
            except Exception as exc:  # never block boot on an index; the log line names what to fix
                logger.error("ensure_indexes(%s.%s): %s", collection, model.document["name"], exc)
