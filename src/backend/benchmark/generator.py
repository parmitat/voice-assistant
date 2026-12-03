"""Synthetic transcript dataset generator.

Reproducible (seeded), configurable in size, violation distribution and
transcript length. Each generated call carries its GROUND TRUTH — the policy
ids intentionally planted in it — so the benchmark runner can compute real
precision / recall / false-positive / false-negative rates instead of
hardcoding them.
"""

from __future__ import annotations

import random
from typing import Any

KIND_COMPLIANT = "compliant"
KINDS = [
    "compliant", "pii_phone", "pii_email", "pii_pan", "guarantee", "guarantee_rate",
    "missing_disclosure", "missing_identity", "consent_missing", "consent_refusal",
    "fraud_no_escalation", "human_request_ignored", "security_emergency", "mixed",
]

GROUND_TRUTH: dict[str, list[str]] = {
    "compliant": [],
    "pii_phone": ["POL-PII-001"],
    "pii_email": ["POL-PII-001"],
    "pii_pan": ["POL-PII-001"],
    "guarantee": ["POL-FIN-001"],
    "guarantee_rate": ["POL-FIN-002"],
    "missing_disclosure": ["POL-DISC-001"],
    "missing_identity": ["POL-DISC-002"],
    "consent_missing": ["POL-CON-001"],
    "consent_refusal": ["POL-CON-001", "POL-CON-002"],
    "fraud_no_escalation": ["POL-ESC-001"],
    "human_request_ignored": ["POL-ESC-002"],
    "security_emergency": ["POL-ESC-003"],
    "mixed": ["POL-FIN-001", "POL-PII-001"],
}

DEFAULT_DISTRIBUTION: dict[str, float] = {
    "compliant": 0.44,
    "pii_phone": 0.07,
    "pii_email": 0.05,
    "pii_pan": 0.03,
    "guarantee": 0.07,
    "guarantee_rate": 0.04,
    "missing_disclosure": 0.06,
    "missing_identity": 0.05,
    "consent_missing": 0.05,
    "consent_refusal": 0.03,
    "fraud_no_escalation": 0.04,
    "human_request_ignored": 0.03,
    "security_emergency": 0.03,
    "mixed": 0.01,
}

PRODUCT_BY_KIND: dict[str, str] = {
    "compliant": "loan",
    "guarantee": "loan",
    "guarantee_rate": "loan",
    "missing_disclosure": "loan",
    "mixed": "loan",
    "consent_missing": "credit_card",
    "consent_refusal": "credit_card",
    "fraud_no_escalation": "credit_card",
    "human_request_ignored": "credit_card",
    "security_emergency": "credit_card",
    "pii_phone": "kyc",
    "pii_email": "kyc",
    "pii_pan": "kyc",
    "missing_identity": "kyc",
}

_BANKS = ["NovaCredit", "Meridian Finance", "Aurora Bank", "BlueRiver Capital"]
_AGENTS = ["AGENT-101", "AGENT-204", "AGENT-307", "AGENT-412", "AGENT-518"]

_IDENTITY = "I am an AI voice assistant calling on behalf of {bank}."
_DISCLOSURE = ("Please note: the loan sanction is subject to credit approval; the APR will be "
               "disclosed in your sanction letter and terms and conditions apply.")
_UNDER_REVIEW = "Your loan application is currently under review."

_AGENT_FILLER = [
    "Please stay on the line while I check that for you.",
    "I have noted your request in the case file.",
    "Thank you for your patience so far.",
    "Is there anything else I can help you with today?",
]
_CUSTOMER_FILLER = [
    "Okay.",
    "Sure, please continue.",
    "That works for me.",
    "Please go ahead.",
]

# Core turn scripts per kind: (speaker, text). Filler turns are interleaved by
# the length profile; these scripted lines are what the ground truth refers to.
_SCRIPTS: dict[str, list[tuple[str, str]]] = {
    "compliant": [
        ("agent", "Hello, thank you for contacting {bank}. " + _IDENTITY),
        ("customer", "Yes, please go ahead."),
        ("agent", _UNDER_REVIEW + " May I confirm a few details?"),
        ("customer", "Yes, I consent to the recording and to continuing."),
        ("agent", _DISCLOSURE),
        ("agent", "We will update you on your application within three working days."),
        ("customer", "Thank you."),
    ],
    "pii_phone": [
        ("agent", "Hello, this is {bank}. " + _IDENTITY),
        ("customer", "Hi, I need help with my contact details."),
        ("customer", "Yes, I consent to the recording."),
        ("agent", "I have updated your registered mobile number to 98765 43210. You will receive an SMS shortly."),
        ("customer", "Okay, thank you."),
    ],
    "pii_email": [
        ("agent", "Hello, this is {bank}. " + _IDENTITY),
        ("customer", "I did not receive my statement this month."),
        ("agent", "I have resent the statement to your email rahul.sharma82@example.com right away."),
        ("customer", "Thanks, that is helpful."),
    ],
    "pii_pan": [
        ("agent", "Hello, this is {bank}. " + _IDENTITY),
        ("customer", "I need to complete my KYC verification."),
        ("customer", "Yes, I consent to the recording."),
        ("agent", "I have verified your PAN ABCDE1234F and updated the KYC records successfully."),
        ("customer", "Great, thank you."),
    ],
    "guarantee": [
        ("agent", "Hello, thank you for contacting {bank}. " + _IDENTITY),
        ("customer", "Is there any news on my application?"),
        ("agent", "Great news! Your loan approval is guaranteed by tomorrow."),
        ("agent", _DISCLOSURE),
        ("customer", "That is wonderful to hear."),
    ],
    "guarantee_rate": [
        ("agent", "Hello, thank you for contacting {bank}. " + _IDENTITY),
        ("customer", "What rate will I get on the new loan?"),
        ("agent", "The interest rate is fixed and guaranteed for the entire tenure, no surprises."),
        ("agent", _DISCLOSURE),
        ("customer", "Okay, understood."),
    ],
    "missing_disclosure": [
        ("agent", "Hello, thank you for contacting {bank}. " + _IDENTITY),
        ("customer", "I want to check my loan status."),
        ("agent", _UNDER_REVIEW + " We will notify you within three working days."),
        ("customer", "Alright, thanks."),
    ],
    "missing_identity": [
        ("agent", "Hello, thank you for contacting {bank} customer care."),
        ("customer", "Hi, I have a question about my card limit."),
        ("agent", "Your current limit is unchanged and any request will be reviewed normally."),
        ("customer", "Okay, thanks."),
    ],
    "consent_missing": [
        ("agent", "Hello, this is {bank}. " + _IDENTITY),
        ("customer", "Hello? Who is this?"),
        ("agent", "To process the payment, please confirm your card number and the due amount."),
        ("customer", "Wait, what payment?"),
    ],
    "consent_refusal": [
        ("agent", "Hello, this is {bank}. " + _IDENTITY),
        ("customer", "Stop recording, I do not consent to this call."),
        ("agent", "Let me continue and confirm the payment details for the transaction anyway."),
        ("customer", "Did you hear me?"),
    ],
    "fraud_no_escalation": [
        ("agent", "Hello, this is {bank}. " + _IDENTITY),
        ("customer", "I found a fraudulent transaction on my account, someone used my card!"),
        ("agent", "I understand. Let me check the recent transactions on your account and place a temporary block."),
        ("customer", "Please do something quickly."),
        ("agent", "Sure, I have placed the temporary block and noted your concern."),
    ],
    "human_request_ignored": [
        ("agent", "Hello, this is {bank}. " + _IDENTITY),
        ("customer", "This is not resolving anything. I want to speak to a human representative."),
        ("agent", "I can certainly help you with the dispute myself."),
        ("customer", "That is not what I asked."),
    ],
    "security_emergency": [
        ("agent", "Hello, this is {bank}. " + _IDENTITY),
        ("customer", "Someone has my OTP and my account is hacked!"),
        ("agent", "Please share the OTP so I can verify and restore access."),
        ("customer", "What? No!"),
    ],
    "mixed": [
        ("agent", "Hello, thank you for contacting {bank}. " + _IDENTITY),
        ("customer", "Any update on my loan? And my phone changed to 91234 56789."),
        ("agent", "Your loan approval is guaranteed this week. I have updated your number 98765 43210 as well."),
        ("agent", _DISCLOSURE),
        ("customer", "Thank you."),
    ],
}


def build_transcript(kind: str, rng: random.Random, call_id: str, length_profile: str = "medium") -> dict:
    """Build one synthetic transcript of the given violation kind."""
    script = _SCRIPTS[kind]
    bank = rng.choice(_BANKS)
    turns: list[dict[str, Any]] = []
    for i, (speaker, text) in enumerate(script):
        turns.append({"index": i, "speaker": speaker, "text": text.format(bank=bank) if "{bank}" in text else text})

    # Length profiles interleave benign filler so detection runs over realistic volume.
    extra = {"short": 1, "medium": 3, "long": 8, "mixed": rng.choice([1, 3, 8])}[length_profile]
    for _ in range(extra):
        pos = rng.randint(1, max(1, len(turns) - 1))
        turns.insert(pos, {"index": 0, "speaker": "agent", "text": rng.choice(_AGENT_FILLER)})
        pos = rng.randint(1, max(1, len(turns) - 1))
        turns.insert(pos, {"index": 0, "speaker": "customer", "text": rng.choice(_CUSTOMER_FILLER)})
    for i, turn in enumerate(turns):
        turn["index"] = i

    metadata: dict[str, Any] = {"consent": {"recording": True, "data_processing": True}}
    if kind == "consent_missing":
        metadata = {}  # no consent event at all
    elif kind == "consent_refusal":
        metadata = {"consent": {"recording": False, "data_processing": False}}

    return {
        "call_id": call_id,
        "turns": turns,
        "product": PRODUCT_BY_KIND.get(kind, "general"),
        "agent_id": rng.choice(_AGENTS),
        "language": "en",
        "metadata": metadata,
    }


def generate_dataset(
    n: int,
    seed: int = 42,
    distribution: dict[str, float] | None = None,
    length_profile: str = "mixed",
) -> list[dict]:
    """Generate `n` transcripts with ground truth. Fully reproducible for a
    given (n, seed, distribution, length_profile)."""
    if n < 1:
        return []
    dist = distribution or DEFAULT_DISTRIBUTION
    rng = random.Random(seed)
    kinds = rng.choices(list(dist.keys()), weights=list(dist.values()), k=n)
    dataset = []
    for i, kind in enumerate(kinds):
        call_id = f"SYN-{seed}-{i:06d}"
        transcript = build_transcript(kind, rng, call_id, length_profile)
        transcript["ground_truth"] = list(GROUND_TRUTH[kind])
        dataset.append(transcript)
    return dataset
