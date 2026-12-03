"""Unauthorized financial promise detection.

Pattern-based (not exact-phrase) detection over agent sentences, with two
contextual exclusion layers that keep the false-positive rate low:

1. Negation exclusion — a sentence containing negation markers ("we cannot
   guarantee approval", "there is no guarantee") is never flagged.
2. Conditional exclusion — conditional language ("subject to credit approval",
   "post underwriting") is excluded.

Additionally, matches require a financial context noun in the same sentence, so
generic uses of "guarantee" outside a financial promise are not flagged.
"""

from __future__ import annotations

import re

from engine.evidence import build_evidence, mask_text
from engine.errors import PolicyConfigError
from engine.types import Policy, Speaker, Transcript, Violation, SEVERITY_WEIGHTS

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")

DEFAULT_PATTERNS = [
    r"\bguarantee\w*\b",
    r"\b100\s*%\s*(?:guaranteed?|assured|approved|sure)\b",
    r"\b(?:definitely|certainly|absolutely)\s+(?:be\s+)?approv\w+\b",
    r"\b(?:no|zero)\s+chance\s+of\s+(?:rejection|refusal|decline)\b",
    r"\b(?:assured|guaranteed)\s+(?:returns?|profits?|income|approval)\b",
    r"\brisk[\s-]?free\s+(?:returns?|investment|income|profit)\b",
    r"\bpromise(?:d|s)?\s+(?:you\s+)?(?:that\s+)?(?:your\s+)?(?:loan|approval|refund|return|waiver|settlement)\b",
    r"\bwe\s+will\s+make\s+sure\s+(?:you\s+get|it\s+gets)\s+approv\w+\b",
]

DEFAULT_RATE_PATTERNS = [
    r"\b(?:interest\s+rate|roi)\s+(?:is\s+|will\s+be\s+|will\s+remain\s+|remains?\s+)?"
    r"(?:fixed|locked|guaranteed|permanent|non[\s-]?negotiable)\b",
    r"\bguaranteed\s+(?:interest\s+)?rate\b",
    r"\binterest\s+rate\s+.{0,30}\bguarantee\w*\b",
]

NEGATION = re.compile(
    r"\b(?:cannot|can't|cant|will\s+not|won't|wont|don't|dont|do\s+not|does\s+not|"
    r"doesn't|doesnt|never|unable|not\s+able|no\s+guarantee|no\s+guarantees|"
    r"not\s+guaranteed|not\s+a\s+guarantee|not\s+promis\w+|no\s+promis\w+|"
    r"no\s+assurance|no\s+assurances|impossible|disclaim\w*|i'm\s+afraid\s+not)\b",
    re.IGNORECASE,
)

CONDITIONAL = re.compile(
    r"\b(?:subject\s+to|depends?\s+on|post\s+underwriting|sole\s+discretion|"
    r"as\s+per\s+policy|tentative|only\s+if)\b",
    re.IGNORECASE,
)

FINANCIAL_NOUN = re.compile(
    r"\b(?:loan|approv\w+|return|returns|profit|profits|refund|waiver|settlement|"
    r"income|emi|interest|sanction|sanctioned|credit\s+card|limit\s+increase|"
    r"discount|cashback|reward|payout)\b",
    re.IGNORECASE,
)


def _compile_list(patterns: list[str], policy_id: str) -> list[re.Pattern[str]]:
    compiled: list[re.Pattern[str]] = []
    for raw in patterns:
        try:
            compiled.append(re.compile(raw, re.IGNORECASE))
        except re.error as exc:
            raise PolicyConfigError(
                f"policy {policy_id}: invalid rule pattern {raw!r}: {exc}"
            ) from exc
    return compiled


def detect(transcript: Transcript, policy: Policy) -> list[Violation]:
    rule = policy.rule or {}
    variant = rule.get("variant", "promise")
    patterns = _compile_list(
        list(rule.get("patterns") or (DEFAULT_RATE_PATTERNS if variant == "interest_rate" else DEFAULT_PATTERNS)),
        policy.policy_id,
    )
    use_negation = bool(rule.get("negation_exclusions", True))
    require_financial = bool(rule.get("require_financial_context", variant != "interest_rate"))
    # Sentences owned by a more specific policy (e.g. interest-rate guarantees ->
    # POL-FIN-002) are excluded so one sentence is not double-counted.
    exclude_raw = rule.get("exclude_patterns")
    if exclude_raw is None:
        exclude_raw = [r"\binterest\s+rate\b|\broi\b"] if variant == "promise" else []
    excludes = _compile_list(list(exclude_raw), policy.policy_id)

    violations: list[Violation] = []
    weight = SEVERITY_WEIGHTS[policy.severity.value]
    for turn in transcript.turns:
        if turn.speaker is not Speaker.AGENT:
            # Quoted customer speech is never an agent violation.
            continue
        for sentence in SENTENCE_SPLIT.split(turn.text):
            if use_negation and NEGATION.search(sentence):
                continue
            if CONDITIONAL.search(sentence):
                continue
            if any(ex.search(sentence) for ex in excludes):
                continue
            if require_financial and not FINANCIAL_NOUN.search(sentence):
                continue
            for pattern in patterns:
                match = pattern.search(sentence)
                if not match:
                    continue
                # Re-anchor the match span within the full turn text.
                span = _locate(turn.text, sentence, match)
                violations.append(Violation(
                    policy_id=policy.policy_id,
                    policy_name=policy.name,
                    policy_version=policy.version,
                    category=policy.category,
                    severity=policy.severity,
                    evidence=build_evidence(mask_text(turn.text), turn.index, span[0], span[1], kind="match"),
                    reason=(
                        f"Agent made an unauthorized financial promise (turn {turn.index}): "
                        f"'{match.group(0).strip()}'. Approval and return outcomes must never "
                        f"be guaranteed without underwriting."
                    ),
                    weight=weight,
                ))
                break  # one violation per sentence per policy — no double counting
    return violations


def _locate(turn_text: str, sentence: str, match: re.Match[str]) -> tuple[int, int]:
    """Map a match inside `sentence` back to offsets in the full turn text."""
    base = turn_text.find(sentence)
    if base < 0:
        # Fall back to a direct search of the matched text.
        found = turn_text.find(match.group(0))
        if found >= 0:
            return found, found + len(match.group(0))
        return 0, min(len(turn_text), len(match.group(0)))
    start = base + match.start()
    return start, start + (match.end() - match.start())
