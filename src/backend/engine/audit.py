"""audit_call — the deterministic single-call audit entry point.

Pipeline: normalize -> validate -> run enabled policy detectors -> dedupe ->
score -> build AuditResult. Pure and synchronous; persistence and I/O live in
the service layer.

Invariants owned here:
  I3  identical transcript + identical policy versions -> identical result
      (excluding `processing_ms`, which is operational metadata)
  I5  disabled policies never generate violations
  I4  every violation carries a valid policy reference and evidence
  I12 engine errors surface as status="failed" results, never as silent
      "compliant" outcomes
"""

from __future__ import annotations

import hashlib
import time
from typing import Any, Optional, Sequence

from engine.detectors import DETECTORS
from engine.errors import EngineError, InputValidationError, PolicyConfigError, UnknownPolicyCategory
from engine.normalization import normalize_transcript
from engine.scoring import compute_score
from engine.types import (
    ENGINE_VERSION,
    AuditResult,
    AuditStatus,
    ComplianceStatus,
    Policy,
    Transcript,
    Violation,
    failed_result,
)


def policy_set_hash(policies: Sequence[Policy]) -> str:
    """Stable fingerprint of an (enabled) policy set + versions."""
    payload = ";".join(sorted(f"{p.policy_id}:v{p.version}" for p in policies))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _dedupe(violations: list[Violation]) -> list[Violation]:
    """Collapse duplicate detections (same policy + same evidence span) so a
    repeated phrase cannot inflate the risk score."""
    seen: set[tuple[str, str, Optional[int], Optional[int], str]] = set()
    unique: list[Violation] = []
    for violation in violations:
        key = (
            violation.policy_id,
            violation.evidence.kind,
            violation.evidence.turn_index,
            violation.evidence.start,
            violation.evidence.text,
        )
        if key in seen:
            continue
        seen.add(key)
        unique.append(violation)
    return unique


def audit_call(
    transcript: Any,
    policies: Sequence[Policy],
    metadata: dict[str, Any] | None = None,
) -> AuditResult:
    """Audit one call transcript against a policy set.

    Raises `InputValidationError` for structurally invalid input (callers must
    surface it as a structured 422 — invariant I9) and `EngineError` when a
    detector/policy fails. Use `audit_call_safe` where failures must degrade to
    a status="failed" result instead (batch processing, invariant I12).
    """
    started = time.perf_counter()

    try:
        norm: Transcript = normalize_transcript(transcript, metadata)
    except InputValidationError:
        raise  # I9: invalid input fails loudly with structured errors

    # I5: disabled policies are never evaluated.
    active = sorted((p for p in policies if p.enabled), key=lambda p: p.policy_id)

    violations: list[Violation] = []
    for policy in active:
        detector = DETECTORS.get(policy.category)
        if detector is None:
            raise UnknownPolicyCategory(
                f"policy {policy.policy_id} declares unknown category '{policy.category}'"
            )
        try:
            violations.extend(detector(norm, policy))
        except PolicyConfigError:
            raise
        except Exception as exc:  # unexpected detector failure -> failed audit, not a crash
            raise EngineError(f"detector for policy {policy.policy_id} failed: {exc}") from exc

    violations = _dedupe(violations)
    violations.sort(key=lambda v: (
        v.policy_id,
        v.evidence.turn_index if v.evidence.turn_index is not None else -1,
        v.evidence.start if v.evidence.start is not None else -1,
    ))

    breakdown = compute_score(violations)
    severity_summary = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for violation in violations:
        severity_summary[violation.severity.value] += 1

    elapsed_ms = round((time.perf_counter() - started) * 1000, 3)
    return AuditResult(
        call_id=norm.call_id,
        status=AuditStatus.COMPLETED,
        compliance_status=ComplianceStatus.NON_COMPLIANT if violations else ComplianceStatus.COMPLIANT,
        risk_score=breakdown.score,
        risk_category=breakdown.category,
        violation_count=len(violations),
        violations=violations,
        categories=sorted({v.category for v in violations}),
        severity_summary=severity_summary,
        score_breakdown=breakdown,
        processing_ms=elapsed_ms,
        policy_versions={p.policy_id: p.version for p in active},
        policy_set_hash=policy_set_hash(active),
        policies_evaluated=[p.policy_id for p in active],
        engine_version=ENGINE_VERSION,
    )


def audit_call_safe(
    transcript: Any,
    policies: Sequence[Policy],
    metadata: dict[str, Any] | None = None,
) -> AuditResult:
    """`audit_call` that never raises: invalid input and engine failures become
    status="failed" AuditResults — a failure is always distinguishable from a
    compliant audit (I12) and a batch never loses an item (I10)."""
    active = [p for p in policies if p.enabled]
    versions = {p.policy_id: p.version for p in active}
    psh = policy_set_hash(active)

    call_id = "unknown"
    if isinstance(transcript, dict):
        raw_id = transcript.get("call_id")
        if isinstance(raw_id, str) and raw_id.strip():
            call_id = raw_id.strip()
    elif isinstance(transcript, Transcript):
        call_id = transcript.call_id

    try:
        return audit_call(transcript, policies, metadata)
    except InputValidationError as exc:
        return failed_result(
            call_id,
            f"validation_failed: {exc.payload()}",
            policy_versions=versions,
            policy_set_hash=psh,
        )
    except EngineError as exc:
        return failed_result(call_id, f"engine_error: {exc}", policy_versions=versions, policy_set_hash=psh)
