"""Adversarial scenarios ADV-01..18 — detection AND correct non-detection."""

import pytest

# One loop for the module: the shared motor client binds to the loop it first runs on.
pytestmark = pytest.mark.asyncio(loop_scope="session")

from adversarial.scenarios import SCENARIOS, run_scenarios


@pytest.mark.parametrize("scenario_id", [s["id"] for s in SCENARIOS])
async def test_adversarial(scenario_id):
    [result] = await run_scenarios(only=[scenario_id])
    assert result["passed"], f"{scenario_id} failed: {result['detail']}"
