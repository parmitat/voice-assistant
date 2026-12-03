"""Detector registry — maps policy categories to detector implementations."""

from typing import Callable

from engine.detectors import consent, disclosures, escalation, financial_promises, pii, rules
from engine.types import Policy, Transcript, Violation

# Category -> detector. Every detector is a pure function:
#     detect(transcript: Transcript, policy: Policy) -> list[Violation]
DETECTORS: dict[str, Callable[[Transcript, Policy], list[Violation]]] = {
    "pii": pii.detect,
    "financial_promise": financial_promises.detect,
    "disclosure": disclosures.detect,
    "consent": consent.detect,
    "escalation": escalation.detect,
    "custom": rules.detect,
}

__all__ = ["DETECTORS", "consent", "disclosures", "escalation", "financial_promises", "pii", "rules"]
