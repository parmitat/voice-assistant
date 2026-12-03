"""Core engine data types.

Pure, deterministic Pydantic models shared by every engine module. No database
or network imports live here — the engine is runnable standalone (tests,
benchmarks, CLIs) exactly as it runs inside the API process.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

ENGINE_VERSION = "1.0.0"

# Documented risk-score formulation: severity-weighted sum, capped at 100.
SEVERITY_WEIGHTS: dict[str, int] = {
    "critical": 40,
    "high": 25,
    "medium": 12,
    "low": 5,
}


class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Speaker(str, Enum):
    AGENT = "agent"
    CUSTOMER = "customer"
    SYSTEM = "system"


class AuditStatus(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"


class ComplianceStatus(str, Enum):
    COMPLIANT = "compliant"
    NON_COMPLIANT = "non_compliant"
    UNKNOWN = "unknown"  # only on failed audits — a failure is never "compliant" (I12)


class CallTurn(BaseModel):
    index: int
    speaker: Speaker
    text: str


class Transcript(BaseModel):
    """Canonical normalized transcript (post `normalization.normalize_transcript`)."""

    call_id: str
    turns: list[CallTurn]
    agent_id: Optional[str] = None
    product: str = "general"
    language: str = "en"
    metadata: dict[str, Any] = Field(default_factory=dict)


class Evidence(BaseModel):
    """Exactly-localized evidence for a violation.

    `text` is always safe to display: PII-bearing spans are masked before the
    evidence object is built (invariant I2). `start`/`end` are character
    offsets into the *masked* turn text — masking is length-preserving so the
    viewer can highlight the exact span.
    """

    text: str
    turn_index: Optional[int] = None
    start: Optional[int] = None
    end: Optional[int] = None
    kind: str = "match"  # match | absence | event | pii.<pattern>


class Violation(BaseModel):
    policy_id: str
    policy_name: str
    policy_version: int
    category: str
    severity: Severity
    evidence: Evidence
    reason: str
    weight: int


class ScoreContribution(BaseModel):
    policy_id: str
    severity: Severity
    weight: int
    reason: str


class ScoreBreakdown(BaseModel):
    raw_score: int
    score: int
    category: str
    weights: dict[str, int]
    contributions: list[ScoreContribution]
    method: str


class AuditResult(BaseModel):
    """Outcome of auditing one call. Deterministic for identical inputs and an
    identical policy set, excluding operational metadata (`processing_ms`,
    `recorded_at`) — invariant I3."""

    call_id: str
    status: AuditStatus = AuditStatus.COMPLETED
    compliance_status: ComplianceStatus = ComplianceStatus.UNKNOWN
    risk_score: int = 0
    risk_category: str = "error"
    violation_count: int = 0
    violations: list[Violation] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)
    severity_summary: dict[str, int] = Field(default_factory=dict)
    score_breakdown: Optional[ScoreBreakdown] = None
    processing_ms: float = 0.0
    policy_versions: dict[str, int] = Field(default_factory=dict)
    policy_set_hash: str = ""
    policies_evaluated: list[str] = Field(default_factory=list)
    engine_version: str = ENGINE_VERSION
    error: Optional[str] = None
    recorded_at: Optional[str] = None  # stamped by persistence, never by the engine


def failed_result(call_id: str, error: str, policy_versions: dict[str, int] | None = None,
                  policy_set_hash: str = "", processing_ms: float = 0.0) -> AuditResult:
    """Uniform shape for a processing failure — distinguishable from compliant (I12)."""
    return AuditResult(
        call_id=call_id,
        status=AuditStatus.FAILED,
        compliance_status=ComplianceStatus.UNKNOWN,
        risk_score=0,
        risk_category="error",
        violation_count=0,
        violations=[],
        categories=[],
        severity_summary={},
        score_breakdown=None,
        processing_ms=processing_ms,
        policy_versions=policy_versions or {},
        policy_set_hash=policy_set_hash,
        policies_evaluated=[],
        engine_version=ENGINE_VERSION,
        error=error,
    )


class Policy(BaseModel):
    """Configurable policy record. Rules live in data (`rule`), never in the UI
    or hard-coded detector branches, so new policies evaluate without engine
    changes (category dispatch + generic rule detector)."""

    policy_id: str
    name: str
    description: str = ""
    category: str  # one of POLICY_CATEGORIES
    severity: Severity = Severity.HIGH
    enabled: bool = True
    rule: dict[str, Any] = Field(default_factory=dict)
    version: int = 1
    created_at: Optional[str] = None
    updated_at: Optional[str] = None


class BatchReport(BaseModel):
    """Result of a bounded-concurrency batch run — result[i] corresponds to
    input[i], so no submitted call can silently disappear (invariant I10)."""

    results: list[AuditResult]
    total: int
    completed: int
    failed: int
    duration_ms: float
