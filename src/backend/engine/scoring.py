"""Transparent, explainable risk scoring.

Formulation (documented, heuristic — not a statistically calibrated probability):

    raw   = Σ weight(severity_v)  for each deduplicated violation v
    score = min(100, raw)

    weight: critical=40, high=25, medium=12, low=5

Risk category bands:
    score == 0        -> clean          (no violations; compliant)
    1  <= score <= 19 -> low
    20 <= score <= 49 -> medium
    50 <= score <= 74 -> high
    75 <= score <= 100-> critical

Duplicate detections of the same violation (same policy + same masked evidence)
are collapsed before scoring so a repeated phrase cannot inflate the score.
"""

from __future__ import annotations

from engine.types import SEVERITY_WEIGHTS, ScoreBreakdown, ScoreContribution, Violation

SCORE_CAP = 100
SCORE_METHOD = (
    "heuristic severity-weighted sum capped at 100 "
    "(critical=40, high=25, medium=12, low=5); "
    "not a statistically calibrated probability"
)


def risk_category(score: int, violation_count: int) -> str:
    if violation_count == 0 and score == 0:
        return "clean"
    if score >= 75:
        return "critical"
    if score >= 50:
        return "high"
    if score >= 20:
        return "medium"
    return "low"


def compute_score(violations: list[Violation]) -> ScoreBreakdown:
    raw = sum(SEVERITY_WEIGHTS[v.severity.value] for v in violations)
    score = min(SCORE_CAP, raw)
    contributions = sorted(
        (
            ScoreContribution(
                policy_id=v.policy_id,
                severity=v.severity,
                weight=SEVERITY_WEIGHTS[v.severity.value],
                reason=v.reason,
            )
            for v in violations
        ),
        key=lambda c: (-c.weight, c.policy_id),
    )
    return ScoreBreakdown(
        raw_score=raw,
        score=score,
        category=risk_category(score, len(violations)),
        weights=dict(SEVERITY_WEIGHTS),
        contributions=contributions,
        method=SCORE_METHOD,
    )
