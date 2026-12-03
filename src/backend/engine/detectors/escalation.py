"""Escalation verification.

Detects high-risk customer situations — suspected fraud, requests for a human
representative, account security emergencies — and flags calls where the agent
failed to acknowledge/escalate after the trigger.

Trigger and acknowledgment vocabularies live in the policy rule (data), and a
custom policy may override them with `trigger_keywords`/`acknowledgment_keywords`.
"""

from __future__ import annotations

import re

from engine.evidence import build_evidence, mask_text
from engine.errors import PolicyConfigError
from engine.types import Policy, Speaker, Transcript, Violation, SEVERITY_WEIGHTS

DEFAULT_ACK = (
    r"\b(?:escalat\w+|transfer(?:ring)?\s+you|connect(?:ing)?\s+you\s+(?:to|with)|"
    r"forward(?:ing)?\s+(?:this|your)|put(?:ting)?\s+you\s+(?:through|across)|"
    r"(?:fraud|security|risk|dispute)\s+team|a\s+supervisor|my\s+supervisor|specialist|"
    r"senior\s+(?:team|department)|report(?:ed)?\s+(?:this\s+)?to\s+(?:our\s+|the\s+)?"
    r"(?:fraud|security|cyber|police))\b"
)


def _compile(pattern: str, policy: Policy, field: str) -> re.Pattern[str]:
    try:
        return re.compile(pattern, re.IGNORECASE)
    except re.error as exc:
        raise PolicyConfigError(f"policy {policy.policy_id}: invalid {field} regex: {exc}") from exc


def detect(transcript: Transcript, policy: Policy) -> list[Violation]:
    rule = policy.rule or {}
    trigger = _compile(rule.get("trigger_keywords", r"(?!)"), policy, "trigger_keywords")
    ack = _compile(rule.get("acknowledgment_keywords", DEFAULT_ACK), policy, "acknowledgment_keywords")
    label = rule.get("label", policy.name.lower())
    weight = SEVERITY_WEIGHTS[policy.severity.value]

    trigger_turn = next(
        (t for t in transcript.turns if t.speaker is Speaker.CUSTOMER and trigger.search(t.text)),
        None,
    )
    if trigger_turn is None:
        return []

    for turn in transcript.turns:
        if turn.index <= trigger_turn.index or turn.speaker is not Speaker.AGENT:
            continue
        if ack.search(turn.text):
            return []  # escalation acknowledged — compliant

    masked_text = mask_text(trigger_turn.text)
    match = trigger.search(trigger_turn.text)
    return [Violation(
        policy_id=policy.policy_id,
        policy_name=policy.name,
        policy_version=policy.version,
        category=policy.category,
        severity=policy.severity,
        evidence=build_evidence(masked_text, trigger_turn.index, match.start(), match.end(), kind="event"),
        reason=(
            f"Customer raised a {label} at turn {trigger_turn.index}, but the agent never "
            f"escalated or acknowledged the need for human intervention in any later turn."
        ),
        weight=weight,
    )]
