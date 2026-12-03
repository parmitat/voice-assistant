"""Root test fixtures for the submission repository.

Tests run fully in-process with zero infrastructure: the backend falls back to
an in-memory MongoDB emulation when MONGO_URL is unset (unique indexes still
enforced), and API tests use FastAPI's TestClient instead of a live server.
"""

import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parent.parent / "src" / "backend"
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("MONGO_URL", "memory://")

API_PREFIX = "/api"


def api_url(path: str = "") -> str:
    return f"{API_PREFIX}{path}"


@pytest.fixture(scope="session")
def _app_client():
    from fastapi.testclient import TestClient

    from server import app

    with TestClient(app, base_url="http://testserver/api") as test_client:
        yield test_client


@pytest.fixture
def client(_app_client):
    """Sync client rooted at /api, same contract as the workspace live-server fixture."""
    return _app_client
