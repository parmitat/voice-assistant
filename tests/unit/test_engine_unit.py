"""Unit tests for the pure engine — no database, no network."""

import random

import pytest

from benchmark.generator import GROUND_TRUTH, KINDS, build_transcript, generate_dataset
from engine import audit_call, default_registry
from engine.errors import InputValidationError
from engine.evidence import mask_text, mask_value
from engine.policies import validate_policy_rule
from engine.scoring import compute_score, risk_category
from engine.types import Evidence, Severity, Violation
from lib.statsutil import percentile


def _t(turns, product="loan", consent=True):
    return {
        "call_id": "UNIT-1",
        "product": product,
        "metadata": {"consent": {"recording": consent}},
        "turns": [{"speaker": s, "text": t} for s, t in turns],
    }


@pytest.mark.parametrize("kind", KINDS)
def test_each_synthetic_kind_matches_ground_truth(kind):
    transcript = build_transcript(kind, random.Random(5), f"UNIT-{kind}", "medium")
    result = audit_call(transcript, default_registry())
    assert sorted({v.policy_id for v in result.violations}) == sorted(GROUND_TRUTH[kind])


def test_mask_value_preserves_length_and_tail():
    assert mask_value("9876543210", "phone") == "********10"
    assert mask_value("ABCDE1234F", "pan") == "******234F"
    assert mask_value("john@x.com", "email") == "j***@x.com"


def test_mask_text_masks_every_pii_kind():
    text = "mail a.b@c.io call 98765 43210 PAN ABCDE1234F ssn 123-45-6789"
    masked = mask_text(text)
    assert len(masked) == len(text)
    for secret in ("a.b@c.io", "98765 43210", "ABCDE1234F", "123-45-6789"):
        assert secret not in masked


def test_phone_validation_rejects_short_numbers():
    result = audit_call(_t([("agent", "I am an AI voice assistant. Your EMI is 12000 due on 2025-01-05.")], product="general"),
                        default_registry())
    assert not [v for v in result.violations if v.policy_id == "POL-PII-001"]


def test_customer_pii_is_not_an_agent_violation():
    result = audit_call(_t([("agent", "I am an AI voice assistant."), ("customer", "My number is 9876543210")], product="general"),
                        default_registry())
    assert not [v for v in result.violations if v.policy_id == "POL-PII-001"]


def test_score_is_capped_and_categorised():
    def v(sev):
        return Violation(policy_id="P", policy_name="p", policy_version=1, category="custom",
                         severity=sev, evidence=Evidence(text="x"), reason="r", weight=0)
    breakdown = compute_score([v(Severity.CRITICAL)] * 3)
    assert breakdown.raw_score == 120 and breakdown.score == 100 and breakdown.category == "critical"
    assert compute_score([]).category == "clean"
    assert risk_category(12, 1) == "low"
    assert risk_category(25, 1) == "medium"
    assert risk_category(65, 2) == "high"


def test_duplicate_detections_do_not_inflate_score():
    from engine.audit import _dedupe

    def v():
        return Violation(policy_id="POL-FIN-001", policy_name="p", policy_version=1, category="financial_promise",
                         severity=Severity.CRITICAL, evidence=Evidence(text="guaranteed", turn_index=0, start=5, end=15),
                         reason="r", weight=40)
    unique = _dedupe([v(), v(), v()])
    assert len(unique) == 1
    assert compute_score(unique).score == 40


def test_interest_rate_guarantee_owned_by_specialised_policy():
    result = audit_call(_t([("agent", "I am an AI voice assistant. The interest rate is fixed and guaranteed. Subject to credit approval.")]),
                        default_registry())
    ids = {v.policy_id for v in result.violations}
    assert "POL-FIN-002" in ids and "POL-FIN-001" not in ids


def test_validate_policy_rule():
    assert validate_policy_rule("custom", {"kind": "regex_match", "patterns": ["ok"]}) == []
    assert validate_policy_rule("custom", {"kind": "regex_match", "patterns": ["[bad"]})
    assert validate_policy_rule("disclosure", {"required_any": []})
    assert validate_policy_rule("nope", {})
    assert validate_policy_rule("escalation", {}) == ["'trigger_keywords' is required"]


def test_invalid_speaker_raises_structured_error():
    with pytest.raises(InputValidationError) as exc:
        audit_call({"call_id": "X", "turns": [{"speaker": "robot", "text": "hi"}]}, default_registry())
    assert exc.value.payload()["issues"][0]["code"] == "invalid_speaker"


def test_generator_is_reproducible():
    assert generate_dataset(50, seed=9) == generate_dataset(50, seed=9)
    assert generate_dataset(50, seed=9) != generate_dataset(50, seed=10)


def test_percentile():
    assert percentile([], 50) == 0.0
    assert percentile([1, 2, 3, 4], 50) == 2.5
    assert percentile(list(range(101)), 99) == 99
