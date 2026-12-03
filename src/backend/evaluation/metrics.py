"""Evaluate the engine on the hand-written held-out set and report honest metrics."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from engine import audit_call, default_registry
from evaluation.holdout import HOLDOUT


def evaluate_holdout() -> dict[str, Any]:
    policies = default_registry()
    tp = fp = fn = 0
    per_policy: dict[str, dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    errors: list[dict[str, Any]] = []
    for case in HOLDOUT:
        transcript = {k: v for k, v in case.items() if k not in ("labels", "note")}
        detected = {v.policy_id for v in audit_call(transcript, policies).violations}
        expected = set(case["labels"])
        for pid in detected & expected:
            tp += 1
            per_policy[pid]["tp"] += 1
        for pid in detected - expected:
            fp += 1
            per_policy[pid]["fp"] += 1
        for pid in expected - detected:
            fn += 1
            per_policy[pid]["fn"] += 1
        if detected != expected:
            errors.append({"call_id": case["call_id"], "note": case["note"],
                           "missed": sorted(expected - detected), "false_positive": sorted(detected - expected)})
    tn = len(HOLDOUT) * len(policies) - tp - fp - fn
    return {
        "cases": len(HOLDOUT),
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": round(tp / (tp + fp), 4) if tp + fp else None,
        "recall": round(tp / (tp + fn), 4) if tp + fn else None,
        "fpr": round(fp / (fp + tn), 4) if fp + tn else None,
        "exact_match_rate": round((len(HOLDOUT) - len(errors)) / len(HOLDOUT), 4),
        "per_policy": dict(per_policy),
        "errors": errors,
    }
