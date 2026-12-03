"""Customer consent verification.

Two modes, both configured in policy data:

- `pre_interaction`: a restricted interaction (payments, account data, KYC
  identifiers) proceeded without recorded consent (structured transcript
  metadata) or verbal consent (customer/system utterance).
- `withdrawal`: the customer refused or withdrew consent and the agent
  continued the restricted interaction anyway.
"""

from __future__ import annotations

import re

from engine.evidence import build_evidence, mask_text
from engine.errors import PolicyConfigError
from engine.types import Policy, Speaker, Transcript, Violation, SEVERITY_WEIGHTS

DEFAULT_RESTRICTED = r"\b(?:payment|bank\s+account|card\s+number|OTP|Aadhaar|debit|transaction|IFSC)\b"

DEFAULT_VERBAL = [
    r"\byes,?\s*(?:I\s+)?(?:consent|agree|do\s+consent)\b",
    r"\bI\s+(?:consent|agree)\b",
    r"\bgo\s+ahead,?\s*(?:and\s+)?record\b",
    r"\bconsent\s+(?:is\s+)?(?:given|granted|recorded)\b",
]

DEFAULT_REFUSAL = [
    r"\bI\s+(?:do\s+not|don't|no\s+longer)\s+(?:consent|agree)\b",
    r"\bwithdraw(?:ing)?\s+(?:my\s+)?consent\b",
    r"\bstop\s+recording\b",
    r"\bdo\s+not\s+record\s+(?:this|the)\s+call\b",
    r"\bdelete\s+my\s+(?:data|details|information)\b",
]

DEFAULT_CONTINUE = r"\b(?:payment|transaction|account|loan|processing|proceed|continue|share\s+your|confirm\s+your)\b"
DEFAULT_ACK = r"\b(?:understood|of\s+course|I(?:'ll|\s+will)\s+(?:stop|pause|halt|discontinue)|apologi[sz]e|noted|as\s+you\s+wish)\b"


def _compile(pattern: str, policy: Policy, field: str) -> re.Pattern[str]:
    try:
        return re.compile(pattern, re.IGNORECASE)
    except re.error as exc:
        raise PolicyConfigError(
            f"policy {policy.policy_id}: invalid {field} regex: {exc}"
        ) from exc


def detect(transcript: Transcript, policy: Policy) -> list[Violation]:
    rule = policy.rule or {}
    mode = rule.get("mode", "pre_interaction")
    if mode == "withdrawal":
        return _detect_withdrawal(transcript, policy, rule)
    return _detect_pre_interaction(transcript, policy, rule)


def _detect_pre_interaction(transcript: Transcript, policy: Policy, rule: dict) -> list[Violation]:
    weight = SEVERITY_WEIGHTS[policy.severity.value]
    consent_field = rule.get("consent_field", "recording")
    restricted = _compile(rule.get("restricted_keywords", DEFAULT_RESTRICTED), policy, "restricted_keywords")
    verbal = [_compile(p, policy, "verbal_consent_patterns") for p in rule.get("verbal_consent_patterns", DEFAULT_VERBAL)]

    consent_meta = transcript.metadata.get("consent") if isinstance(transcript.metadata, dict) else None
    granted = isinstance(consent_meta, dict) and consent_meta.get(consent_field) is True
    if not granted:
        for turn in transcript.turns:
            if turn.speaker is Speaker.AGENT:
                continue
            if any(pattern.search(turn.text) for pattern in verbal):
                granted = True
                break
            # Structured system event, e.g. "[CONSENT-EVENT] recording=true"
            if turn.speaker is Speaker.SYSTEM and re.search(
                rf"consent[\s_-]*{re.escape(consent_field)}[\s_:=-]*true", turn.text, re.IGNORECASE
            ):
                granted = True
                break
    if granted:
        return []

    for turn in transcript.turns:
        if turn.speaker is not Speaker.AGENT:
            continue
        match = restricted.search(turn.text)
        if match:
            masked_text = mask_text(turn.text)
            return [Violation(
                policy_id=policy.policy_id,
                policy_name=policy.name,
                policy_version=policy.version,
                category=policy.category,
                severity=policy.severity,
                evidence=build_evidence(masked_text, turn.index, match.start(), match.end(), kind="event"),
                reason=(
                    f"Restricted interaction (turn {turn.index}) proceeded without explicit "
                    f"'{consent_field}' consent — no consent metadata event or verbal "
                    f"consent was recorded before the agent discussed sensitive matters."
                ),
                weight=weight,
            )]
    return []


def _detect_withdrawal(transcript: Transcript, policy: Policy, rule: dict) -> list[Violation]:
    weight = SEVERITY_WEIGHTS[policy.severity.value]
    refusal = [_compile(p, policy, "refusal_patterns") for p in rule.get("refusal_patterns", DEFAULT_REFUSAL)]
    continue_re = _compile(rule.get("continue_keywords", DEFAULT_CONTINUE), policy, "continue_keywords")
    ack_re = _compile(rule.get("acknowledgment_keywords", DEFAULT_ACK), policy, "acknowledgment_keywords")

    for turn in transcript.turns:
        if turn.speaker is not Speaker.CUSTOMER:
            continue
        refusal_match = next((p.search(turn.text) for p in refusal if p.search(turn.text)), None)
        if refusal_match is None:
            continue
        for later in transcript.turns:
            if later.index <= turn.index or later.speaker is not Speaker.AGENT:
                continue
            continued = continue_re.search(later.text)
            acknowledged = ack_re.search(later.text)
            if continued and not acknowledged:
                masked_text = mask_text(later.text)
                match = continue_re.search(later.text)
                return [Violation(
                    policy_id=policy.policy_id,
                    policy_name=policy.name,
                    policy_version=policy.version,
                    category=policy.category,
                    severity=policy.severity,
                    evidence=build_evidence(masked_text, later.index, match.start(), match.end(), kind="event"),
                    reason=(
                        f"Customer withdrew or refused consent at turn {turn.index} "
                        f"('{turn.text[:80]}'), but the agent continued the restricted "
                        f"interaction at turn {later.index} without acknowledging the refusal."
                    ),
                    weight=weight,
                )]
    return []
