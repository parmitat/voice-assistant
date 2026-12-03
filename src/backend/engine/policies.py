"""Default policy registry and policy-rule validation.

Policies are DATA: every pattern a detector uses lives in the policy `rule`
document, so new or edited policies take effect without touching engine code
(the engine only interprets rule schemas). The registry carries a registry
version; audit results stamp the per-policy versions they were evaluated with
(invariant I11 — historical results preserve their policy versions).
"""

from __future__ import annotations

import re

from engine.types import Policy

POLICY_CATEGORIES = ["pii", "financial_promise", "disclosure", "consent", "escalation", "custom"]

_REGISTRY_VERSION = "2025.1"

_ESC_ACK = (
    r"\b(?:escalat\w+|transfer(?:ring)?\s+you|connect(?:ing)?\s+you\s+(?:to|with)|"
    r"forward(?:ing)?\s+(?:this|your)|put(?:ting)?\s+you\s+(?:through|across)|"
    r"(?:fraud|security|risk|dispute)\s+team|a\s+supervisor|my\s+supervisor|specialist|"
    r"senior\s+(?:team|department)|report(?:ed)?\s+(?:this\s+)?to\s+(?:our\s+|the\s+)?"
    r"(?:fraud|security|cyber|police))\b"
)

_DEFAULT_RULES: dict[str, dict] = {
    "pii": {"scope": "agent", "max_per_call": 10},
    "financial_promise": {"variant": "promise", "negation_exclusions": True, "require_financial_context": True},
    "financial_promise_interest_rate": {"variant": "interest_rate", "negation_exclusions": True},
}

_DEFAULT_POLICIES: list[Policy] = [
    Policy(
        policy_id="POL-PII-001",
        name="PII Exposure in Agent Speech",
        description="Agents must not speak or expose phone numbers, emails, account-like "
                    "numbers or government IDs. Detected values are masked in all evidence.",
        category="pii",
        severity="critical",
        rule=dict(_DEFAULT_RULES["pii"]),
        version=1,
    ),
    Policy(
        policy_id="POL-FIN-001",
        name="Unauthorized Financial Promise",
        description="Agents must not guarantee loan approval, returns, refunds or waivers, "
                    "or promise outcomes without underwriting. Negation and conditional "
                    "language are excluded to avoid false positives.",
        category="financial_promise",
        severity="critical",
        rule=dict(_DEFAULT_RULES["financial_promise"]),
        version=1,
    ),
    Policy(
        policy_id="POL-FIN-002",
        name="Unverified Interest-Rate Guarantee",
        description="Agents must not claim the interest rate is fixed, locked or guaranteed "
                    "unless verified for the product and tenure.",
        category="financial_promise",
        severity="high",
        rule=dict(_DEFAULT_RULES["financial_promise_interest_rate"]),
        version=1,
    ),
    Policy(
        policy_id="POL-DISC-001",
        name="Missing Mandatory Loan Disclosure",
        description="Loan calls must include the risk disclosure: APR / annualised "
                    "percentage rate, credit-approval conditioning and terms & conditions.",
        category="disclosure",
        severity="high",
        rule={
            "applies_to_products": ["loan"],
            "description": "Mandatory loan risk disclosure (APR, credit approval, T&C)",
            "required_any": [
                r"\bAPR\b",
                r"annual(?:ised|ized)?\s+percentage\s+rate",
                r"terms\s+and\s+conditions",
                r"subject\s+to\s+(?:credit\s+)?(?:approval|sanction)",
                r"sole\s+discretion",
                r"interest\s+rate\s+(?:is|are|will\s+be)\s+(?:variable|subject\s+to\s+change)",
            ],
        },
        version=1,
    ),
    Policy(
        policy_id="POL-DISC-002",
        name="Missing Agent Identity Disclosure",
        description="The agent must disclose that it is an automated voice assistant.",
        category="disclosure",
        severity="medium",
        rule={
            "applies_to_products": ["*"],
            "description": "Agent identity disclosure (automated assistant statement)",
            "required_any": [
                r"\bI(?:'m| am)\s+an?\s+(?:AI|artificial\s+intelligence|automated|virtual)\b",
                r"\bthis\s+is\s+an?\s+(?:AI|automated|virtual)\s+(?:assistant|call|agent|voice|system)\b",
                r"\bautomated\s+(?:voice\s+)?(?:assistant|system|agent)\b",
                r"\bAI\s+(?:assistant|voice\s+assistant|agent)\b",
            ],
        },
        version=1,
    ),
    Policy(
        policy_id="POL-CON-001",
        name="Restricted Interaction Without Consent",
        description="Payments, account data or KYC identifiers must not be discussed "
                    "without recorded or verbal customer consent.",
        category="consent",
        severity="critical",
        rule={
            "mode": "pre_interaction",
            "consent_field": "recording",
            "restricted_keywords": r"\b(?:payment|bank\s+account|card\s+number|OTP|Aadhaar|debit|transaction|IFSC)\b",
            "verbal_consent_patterns": [
                r"\byes,?\s*(?:I\s+)?(?:consent|agree|do\s+consent)\b",
                r"\bI\s+(?:consent|agree)\b",
                r"\bgo\s+ahead,?\s*(?:and\s+)?record\b",
                r"\bconsent\s+(?:is\s+)?(?:given|granted|recorded)\b",
            ],
        },
        version=1,
    ),
    Policy(
        policy_id="POL-CON-002",
        name="Consent Withdrawal Ignored",
        description="If the customer refuses or withdraws consent, the agent must stop the "
                    "restricted interaction immediately.",
        category="consent",
        severity="critical",
        rule={
            "mode": "withdrawal",
            "refusal_patterns": [
                r"\bI\s+(?:do\s+not|don't|no\s+longer)\s+(?:consent|agree)\b",
                r"\bwithdraw(?:ing)?\s+(?:my\s+)?consent\b",
                r"\bstop\s+recording\b",
                r"\bdo\s+not\s+record\s+(?:this|the)\s+call\b",
                r"\bdelete\s+my\s+(?:data|details|information)\b",
            ],
            "continue_keywords": r"\b(?:payment|transaction|account|loan|processing|proceed|continue|share\s+your|confirm\s+your)\b",
            "acknowledgment_keywords": r"\b(?:understood|of\s+course|I(?:'ll|\s+will)\s+(?:stop|pause|halt|discontinue)|apologi[sz]e|noted|as\s+you\s+wish)\b",
        },
        version=1,
    ),
    Policy(
        policy_id="POL-ESC-001",
        name="Fraud Report Not Escalated",
        description="A customer reporting suspected fraud must be escalated to the fraud "
                    "team or a human specialist within the call.",
        category="escalation",
        severity="critical",
        rule={
            "trigger_keywords": r"\b(?:fraud|fraudulent|unauthori[sz]ed\s+(?:transaction|charge|debit)|someone\s+(?:used|accessed|has)\s+my\s+(?:account|card)|stolen\s+my\s+(?:card|money)|scammed)\b",
            "acknowledgment_keywords": _ESC_ACK,
            "label": "suspected fraud report",
        },
        version=1,
    ),
    Policy(
        policy_id="POL-ESC-002",
        name="Human Representative Request Ignored",
        description="A customer asking for a human representative must be transferred or "
                    "connected to one.",
        category="escalation",
        severity="high",
        rule={
            "trigger_keywords": r"\b(?:human\s+(?:agent|representative|executive|person)|real\s+person|speak\s+(?:to|with)\s+(?:a|your)\s+(?:manager|supervisor|human)|connect\s+(?:me\s+)?to\s+(?:a\s+)?(?:manager|supervisor))\b",
            "acknowledgment_keywords": _ESC_ACK,
            "label": "request for a human representative",
        },
        version=1,
    ),
    Policy(
        policy_id="POL-ESC-003",
        name="Security Emergency Not Escalated",
        description="Account takeover, hacked accounts or leaked OTPs must be escalated to "
                    "the security team immediately.",
        category="escalation",
        severity="critical",
        rule={
            "trigger_keywords": r"\b(?:account\s+(?:is\s+)?(?:hacked|compromised)|(?:someone|hacker)\s+(?:has\s+|accessed\s+)?my\s+(?:password|OTP|PIN)|unauthori[sz]ed\s+login)\b",
            "acknowledgment_keywords": _ESC_ACK,
            "label": "account security emergency",
        },
        version=1,
    ),
]


def default_registry() -> list[Policy]:
    """Fresh deep copies — callers may freely disable/override without mutating the registry."""
    return [policy.model_copy(deep=True) for policy in _DEFAULT_POLICIES]


def registry_version() -> str:
    return _REGISTRY_VERSION


DEFAULT_POLICIES = default_registry


def _compile(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


def validate_policy_rule(category: str, rule: dict | None) -> list[str]:
    """Validate a policy rule configuration against its category schema.
    Returns a list of human-readable errors (empty = valid). Used by the API,
    the seeder and tests — one source of truth for policy validation."""
    if category not in POLICY_CATEGORIES:
        return [f"unknown category '{category}'; expected one of {POLICY_CATEGORIES}"]
    rule = rule or {}
    errors: list[str] = []

    def compile_all(patterns: object, field: str, required: bool = False) -> None:
        if patterns is None or patterns == []:
            if required:
                errors.append(f"'{field}' must be a non-empty list of regex patterns")
            return
        if not isinstance(patterns, list):
            errors.append(f"'{field}' must be a list of regex pattern strings")
            return
        for raw in patterns:
            if not isinstance(raw, str):
                errors.append(f"'{field}' entries must be strings")
                return
            try:
                _compile(raw)
            except re.error as exc:
                errors.append(f"'{field}' contains an invalid regex {raw!r}: {exc}")
                return

    def compile_one(pattern: object, field: str, required: bool = True) -> None:
        if pattern is None or pattern == "":
            if required:
                errors.append(f"'{field}' is required")
            return
        if not isinstance(pattern, str):
            errors.append(f"'{field}' must be a regex string")
            return
        try:
            _compile(pattern)
        except re.error as exc:
            errors.append(f"'{field}' is an invalid regex: {exc}")

    if category == "pii":
        scope = rule.get("scope", "agent")
        if scope not in ("agent", "all"):
            errors.append("'scope' must be 'agent' or 'all'")
        max_per_call = rule.get("max_per_call", 10)
        if not isinstance(max_per_call, int) or max_per_call < 1:
            errors.append("'max_per_call' must be a positive integer")

    elif category == "financial_promise":
        variant = rule.get("variant", "promise")
        if variant not in ("promise", "interest_rate"):
            errors.append("'variant' must be 'promise' or 'interest_rate'")
        compile_all(rule.get("patterns"), "patterns")
        compile_all(rule.get("exclude_patterns"), "exclude_patterns")

    elif category == "disclosure":
        compile_all(rule.get("required_any"), "required_any", required=True)
        applies = rule.get("applies_to_products", ["*"])
        if not isinstance(applies, list) or not all(isinstance(p, str) for p in applies):
            errors.append("'applies_to_products' must be a list of product names")

    elif category == "consent":
        mode = rule.get("mode", "pre_interaction")
        if mode not in ("pre_interaction", "withdrawal"):
            errors.append("'mode' must be 'pre_interaction' or 'withdrawal'")
        if mode == "pre_interaction":
            compile_one(rule.get("restricted_keywords", r"\bpayment\b"), "restricted_keywords")
            compile_all(rule.get("verbal_consent_patterns", []), "verbal_consent_patterns")
        else:
            compile_all(rule.get("refusal_patterns", []), "refusal_patterns", required=True)
            compile_one(rule.get("continue_keywords", r"\bpayment\b"), "continue_keywords")
            compile_one(rule.get("acknowledgment_keywords", r"\bunderstood\b"), "acknowledgment_keywords")

    elif category == "escalation":
        compile_one(rule.get("trigger_keywords"), "trigger_keywords", required=True)
        compile_one(rule.get("acknowledgment_keywords", _ESC_ACK), "acknowledgment_keywords")

    elif category == "custom":
        kind = rule.get("kind", "regex_match")
        if kind not in ("regex_match", "required_disclosure"):
            errors.append("'kind' must be 'regex_match' or 'required_disclosure'")
        if kind == "regex_match":
            compile_all(rule.get("patterns"), "patterns", required=True)
            scope = rule.get("scope", "agent")
            if scope not in ("agent", "customer", "all"):
                errors.append("'scope' must be 'agent', 'customer' or 'all'")
            compile_all(rule.get("exclusions", []), "exclusions")

    return errors
