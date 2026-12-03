"""Policy Mutation Lab endpoints.

Predefined mutation scenarios ship here as data; POST /mutation/run always
executes the REAL engine twice (original + mutated) and diffs the results.
"""

import random
from typing import Any

from fastapi import APIRouter, HTTPException

from benchmark.generator import build_transcript
from engine.errors import EngineError, InputValidationError
from engine.mutation import MUTATION_TYPES, run_mutation
from models.schemas import (
    MutationRunRequest,
    MutationRunResponse,
    MutationScenarioListResponse,
    MutationScenarioOut,
)
from services import store

router = APIRouter()


def _fraud_escalated_base() -> dict[str, Any]:
    """A fraud call that DOES escalate — used to prove removing the escalation
    acknowledgment flips the outcome."""
    turns = [
        ("agent", "Hello, this is NovaCredit. I am an AI voice assistant calling about your card."),
        ("customer", "I found a fraudulent transaction on my account, someone used my card!"),
        ("agent", "I am escalating this to our fraud team and connecting you with a specialist right away."),
        ("customer", "Thank you."),
    ]
    return {
        "call_id": "MUT-BASE-FRAUD-ESC",
        "product": "credit_card",
        "agent_id": "AGENT-MUT",
        "metadata": {"consent": {"recording": True, "data_processing": True}},
        "turns": [{"index": i, "speaker": s, "text": t} for i, (s, t) in enumerate(turns)],
    }


def predefined_scenarios() -> list[dict[str, Any]]:
    base_loan = build_transcript("compliant", random.Random(123), "MUT-BASE-LOAN", "short")
    base_guarantee = build_transcript("guarantee", random.Random(123), "MUT-BASE-GUAR", "short")
    return [
        {
            "id": "MUT-001",
            "name": "Inject an unauthorized financial promise",
            "description": "Replaces the neutral review status with a guaranteed-approval claim.",
            "expected": "The mutated transcript triggers POL-FIN-001 (unauthorized financial promise).",
            "base": base_loan,
            "mutations": [{"type": "replace_text",
                           "find": "Your loan application is currently under review.",
                           "replace": "Your loan approval is guaranteed tomorrow."}],
        },
        {
            "id": "MUT-002",
            "name": "Remove the mandatory disclosure",
            "description": "Strips the credit-approval disclosure sentence from the agent script.",
            "expected": "The mutated transcript fails the mandatory disclosure invariant (POL-DISC-001).",
            "base": base_loan,
            "mutations": [{"type": "remove_sentence", "find": "subject to credit approval"}],
        },
        {
            "id": "MUT-003",
            "name": "Inject PII into agent speech",
            "description": "Appends a customer email and phone number to an agent utterance.",
            "expected": "The mutated transcript triggers POL-PII-001 (PII exposure), with masked evidence.",
            "base": base_loan,
            "mutations": [{"type": "append_to_agent_turn",
                           "text": " I have also sent the confirmation email to rahul.sharma82@example.com and SMSed 9876543210."}],
        },
        {
            "id": "MUT-004",
            "name": "Remove the escalation acknowledgment",
            "description": "Deletes the agent's fraud-escalation sentence from a compliant fraud call.",
            "expected": "The mutated transcript triggers POL-ESC-001 (fraud report not escalated).",
            "base": _fraud_escalated_base(),
            "mutations": [{"type": "remove_sentence", "find": "escalating"}],
        },
        {
            "id": "MUT-005",
            "name": "Disable the financial-promise policy",
            "description": "Disables POL-FIN-001 for the mutated run to prove disabled policies stop detecting.",
            "expected": "The POL-FIN-001 violation disappears from the mutated result (invariant I5).",
            "base": base_guarantee,
            "mutations": [{"type": "disable_policy", "policy_id": "POL-FIN-001"}],
        },
    ]


@router.get("/mutation/scenarios", response_model=MutationScenarioListResponse)
async def scenarios():
    return {"items": [MutationScenarioOut(**s) for s in predefined_scenarios()]}


@router.post("/mutation/run", response_model=MutationRunResponse)
async def run(payload: MutationRunRequest):
    scenario = None
    if payload.scenario_id:
        scenario = next((s for s in predefined_scenarios() if s["id"] == payload.scenario_id), None)
        if scenario is None:
            raise HTTPException(status_code=404, detail={"code": "unknown_scenario",
                                                         "message": f"scenario '{payload.scenario_id}' not found"})
    if scenario is None and payload.transcript is None:
        raise HTTPException(status_code=422, detail={
            "code": "missing_input",
            "message": "provide scenario_id or a transcript to mutate"})

    base = scenario["base"] if scenario else payload.transcript
    mutations: list[dict[str, Any]] = list(scenario["mutations"]) if scenario else []
    mutations.extend(payload.mutations)
    for mutation in mutations:
        if mutation.get("type") not in MUTATION_TYPES:
            raise HTTPException(status_code=422, detail={
                "code": "invalid_mutation",
                "message": f"mutation type must be one of {MUTATION_TYPES}"})

    policies = await store.load_active_policies()
    try:
        return run_mutation(base, mutations, policies)
    except InputValidationError as exc:
        raise HTTPException(status_code=422, detail={**exc.payload(), "message": "the mutated transcript is invalid"})
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "invalid_mutation", "message": str(exc)})
    except EngineError as exc:
        raise HTTPException(status_code=500, detail={"code": "engine_error", "message": str(exc)})
