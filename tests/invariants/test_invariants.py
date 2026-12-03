"""Invariants I1-I12 — each test executes the real check (engine + real Mongo)."""

import pytest

# One loop for the module: the shared motor client binds to the loop it first runs on.
pytestmark = pytest.mark.asyncio(loop_scope="session")

from invariants.checks import CHECKS


@pytest.mark.parametrize("check_id", sorted(CHECKS, key=lambda c: int(c[1:])))
async def test_invariant(check_id):
    result = await CHECKS[check_id]()
    assert result["passed"], f"{check_id} failed: {result['detail']}"
