"""Mandatory disclosure verification.

A disclosure policy declares, in data, the regex alternatives that satisfy it
(APR mention, T&C line, credit-approval language, agent-identity statement…).
If a transcript of an in-scope product contains NO agent utterance matching any
required alternative, the missing disclosure is flagged with absence evidence.
"""

from __future__ import annotations

import re

from engine.evidence import absence_evidence
from engine.errors import PolicyConfigError
from engine.types import Policy, Speaker, Transcript, Violation, SEVERITY_WEIGHTS

_PRODUCT_HINTS: dict[str, re.Pattern[str]] = {
    "loan": re.compile(r"\bloan\b", re.IGNORECASE),
    "credit_card": re.compile(r"\bcredit\s+card\b", re.IGNORECASE),
}


def effective_product(transcript: Transcript) -> str:
    """Explicit transcript product wins; otherwise infer from the transcript text."""
    if transcript.product and transcript.product != "general":
        return transcript.product
    full_text = " ".join(turn.text for turn in transcript.turns)
    for product, hint in _PRODUCT_HINTS.items():
        if hint.search(full_text):
            return product
    return "general"


def _compile_required(rule: dict, policy: Policy) -> list[re.Pattern[str]]:
    raw = rule.get("required_any") or []
    if not raw:
        raise PolicyConfigError(
            f"policy {policy.policy_id}: disclosure rule requires a non-empty 'required_any' list"
        )
    compiled: list[re.Pattern[str]] = []
    for pattern in raw:
        try:
            compiled.append(re.compile(pattern, re.IGNORECASE))
        except re.error as exc:
            raise PolicyConfigError(
                f"policy {policy.policy_id}: invalid required pattern {pattern!r}: {exc}"
            ) from exc
    return compiled


def detect(transcript: Transcript, policy: Policy) -> list[Violation]:
    rule = policy.rule or {}
    applies = rule.get("applies_to_products") or ["*"]
    product = effective_product(transcript)
    if "*" not in applies and product not in applies:
        return []

    required = _compile_required(rule, policy)
    agent_turns = [t for t in transcript.turns if t.speaker is Speaker.AGENT]
    for turn in agent_turns:
        if any(pattern.search(turn.text) for pattern in required):
            return []  # disclosure present — no violation

    description = rule.get("description") or policy.name
    weight = SEVERITY_WEIGHTS[policy.severity.value]
    return [Violation(
        policy_id=policy.policy_id,
        policy_name=policy.name,
        policy_version=policy.version,
        category=policy.category,
        severity=policy.severity,
        evidence=absence_evidence(description, len(agent_turns)),
        reason=(
            f"Mandatory disclosure missing: {description}. No agent utterance matched "
            f"any required disclosure pattern for product '{product}'."
        ),
        weight=weight,
    )]
