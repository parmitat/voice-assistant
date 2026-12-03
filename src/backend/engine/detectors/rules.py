"""Generic rule-based detector for user-authored policies.

Two rule kinds, both fully data-driven (nothing is hard-coded in the UI):

- `regex_match`: flag every scoped utterance matching configured patterns,
  minus configured exclusion patterns.
- `required_disclosure`: flag when none of the required patterns appear
  (delegates to the disclosure detector semantics).
"""

from __future__ import annotations

import re

from engine.evidence import build_evidence, mask_text
from engine.errors import PolicyConfigError
from engine.types import Policy, Speaker, Transcript, Violation, SEVERITY_WEIGHTS


def _compile(pattern: str, policy: Policy, field: str) -> re.Pattern[str]:
    try:
        return re.compile(pattern, re.IGNORECASE)
    except re.error as exc:
        raise PolicyConfigError(f"policy {policy.policy_id}: invalid {field} regex {pattern!r}: {exc}") from exc


def detect(transcript: Transcript, policy: Policy) -> list[Violation]:
    rule = policy.rule or {}
    kind = rule.get("kind", "regex_match")
    if kind == "required_disclosure":
        from engine.detectors import disclosures

        return disclosures.detect(transcript, policy)

    patterns_raw = rule.get("patterns") or []
    if not patterns_raw:
        raise PolicyConfigError(f"policy {policy.policy_id}: 'patterns' must be a non-empty list")
    patterns = [_compile(p, policy, "patterns") for p in patterns_raw]
    exclusions = [_compile(p, policy, "exclusions") for p in rule.get("exclusions", [])]
    scope = rule.get("scope", "agent")
    if scope not in ("agent", "customer", "all"):
        scope = "agent"
    max_per_call = int(rule.get("max_per_call", 10))
    reason_template = rule.get("reason") or (
        f"Utterance matched configured rule pattern(s) of policy {policy.policy_id}."
    )

    weight = SEVERITY_WEIGHTS[policy.severity.value]
    violations: list[Violation] = []
    for turn in transcript.turns:
        if scope == "agent" and turn.speaker is not Speaker.AGENT:
            continue
        if scope == "customer" and turn.speaker is not Speaker.CUSTOMER:
            continue
        if any(exclusion.search(turn.text) for exclusion in exclusions):
            continue
        for pattern in patterns:
            match = pattern.search(turn.text)
            if not match:
                continue
            violations.append(Violation(
                policy_id=policy.policy_id,
                policy_name=policy.name,
                policy_version=policy.version,
                category=policy.category,
                severity=policy.severity,
                evidence=build_evidence(mask_text(turn.text), turn.index, match.start(), match.end(), kind="match"),
                reason=f"{reason_template} (turn {turn.index}, pattern '{pattern.pattern}').",
                weight=weight,
            ))
            break  # one violation per turn per policy — no double counting
        if len(violations) >= max_per_call:
            break
    return violations
