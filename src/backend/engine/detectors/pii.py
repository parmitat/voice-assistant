"""PII detection in agent speech.

Detects phone numbers, email addresses, account-like numbers and government
identification patterns (Aadhaar, PAN, SSN) using configurable patterns with
validation rules. Evidence is masked BEFORE the evidence object is built, so a
full sensitive value never reaches the dashboard or audit log (invariant I2).
"""

from __future__ import annotations

import re

from engine.evidence import _PATTERNS, build_evidence, mask_text, mask_value
from engine.types import Evidence, Policy, Speaker, Transcript, Violation

KIND_LABELS: dict[str, str] = {
    "phone": "phone number",
    "email": "email address",
    "account": "account-like number",
    "card16": "card-like number",
    "aadhaar": "Aadhaar (government ID)",
    "pan": "PAN (government ID)",
    "ssn": "SSN (government ID)",
}


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value)


def detect(transcript: Transcript, policy: Policy) -> list[Violation]:
    rule = policy.rule or {}
    scope = rule.get("scope", "agent")
    max_per_call = int(rule.get("max_per_call", 10))
    if scope not in ("agent", "all"):
        scope = "agent"

    violations: list[Violation] = []
    seen: set[tuple[str, str, str]] = set()
    for turn in transcript.turns:
        if turn.speaker is not Speaker.AGENT and scope != "all":
            continue
        if "@" not in turn.text and not any(ch.isdigit() for ch in turn.text):
            continue  # no PII pattern can match (see evidence._masked_spans)
        masked_text = mask_text(turn.text)
        for kind, pattern in _PATTERNS:
            for match in pattern.finditer(turn.text):
                value = match.group(0)
                # Validation rules: phone candidates must carry 10-13 digits —
                # this rejects dates, amounts and order numbers (fewer FPs).
                if kind == "phone":
                    digit_count = len(_digits(value))
                    if not (10 <= digit_count <= 13):
                        continue
                masked_value = mask_value(value, kind)
                key = (kind, masked_value, turn.text[:40])
                if key in seen:
                    continue
                seen.add(key)
                label = KIND_LABELS.get(kind, kind)
                evidence: Evidence = build_evidence(
                    masked_text, turn.index, match.start(), match.end(), kind=f"pii.{kind}"
                )
                violations.append(Violation(
                    policy_id=policy.policy_id,
                    policy_name=policy.name,
                    policy_version=policy.version,
                    category=policy.category,
                    severity=policy.severity,
                    evidence=evidence,
                    reason=(
                        f"Agent utterance (turn {turn.index}) contains a {label}, "
                        f"masked as '{masked_value}'. Sensitive identifiers must not be "
                        f"spoken or exposed by the agent."
                    ),
                    weight=0,  # weight is stamped by the scoring module
                ))
                if len(violations) >= max_per_call:
                    return _stamp(violations, policy)
    return _stamp(violations, policy)


def _stamp(violations: list[Violation], policy: Policy) -> list[Violation]:
    """Apply the policy severity weight to each violation."""
    from engine.types import SEVERITY_WEIGHTS

    weight = SEVERITY_WEIGHTS[policy.severity.value]
    for violation in violations:
        violation.weight = weight
    return violations
