"""API-layer Pydantic schemas (request/response contracts).

Response models reuse engine types wherever the wire shape IS the engine shape,
extending only where persistence adds fields — one source of truth per type,
mirrored by hand in `frontend/src/types/sentinel.ts`.
"""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field

from engine.types import (
    AuditResult,
    Policy,
    Severity,
    Violation,
)


# ------------------------------------------------------------------ calls --

class CallSubmitRequest(BaseModel):
    transcript: dict[str, Any]
    metadata: dict[str, Any] = Field(default_factory=dict)


class AuditRecord(AuditResult):
    """Persisted audit: engine result + storage metadata."""
    id: str
    agent_id: Optional[str] = None
    product: str = "general"
    max_severity: Optional[Severity] = None
    submitted_at: Optional[str] = None


class CallSubmitResponse(BaseModel):
    audit: AuditRecord
    duplicate: bool


class TurnOut(BaseModel):
    index: int
    speaker: str
    text: str


class CallDetailResponse(BaseModel):
    audit: AuditRecord
    turns: list[TurnOut]
    submitted_at: Optional[str] = None


class CallListResponse(BaseModel):
    items: list[dict[str, Any]]
    total: int


# ---------------------------------------------------------------- policies --

class PolicyCreateRequest(BaseModel):
    policy_id: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z][A-Za-z0-9._-]+$")
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    category: str
    severity: Severity = Severity.HIGH
    enabled: bool = True
    rule: dict[str, Any] = Field(default_factory=dict)


class PolicyUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = None
    severity: Optional[Severity] = None
    enabled: Optional[bool] = None
    rule: Optional[dict[str, Any]] = None


class PolicyListResponse(BaseModel):
    items: list[Policy]


class PolicyVersionEntry(BaseModel):
    policy_id: str
    version: int
    snapshot: dict[str, Any]
    reason: str
    created_at: str


class PolicyVersionResponse(BaseModel):
    items: list[PolicyVersionEntry]


# -------------------------------------------------------------------- labs --

class TestRunRequest(BaseModel):
    suite: str = "all"  # invariants | adversarial | all


class CheckResultOut(BaseModel):
    id: str
    name: str
    description: str = ""
    kind: str = "invariant"
    passed: bool
    duration_ms: float
    detail: str


class SuiteResponse(BaseModel):
    id: str
    suite: str
    started_at: str
    duration_ms: float
    total: int
    passed: int
    failed: int
    results: list[CheckResultOut]


class SuiteHistoryResponse(BaseModel):
    items: list[dict[str, Any]]


class TestCatalogResponse(BaseModel):
    invariants: list[dict[str, str]]
    adversarial: list[dict[str, str]]


class MutationRunRequest(BaseModel):
    scenario_id: Optional[str] = None
    transcript: Optional[dict[str, Any]] = None
    mutations: list[dict[str, Any]] = Field(default_factory=list)


class MutationScenarioOut(BaseModel):
    id: str
    name: str
    description: str
    expected: str
    base: dict[str, Any]
    mutations: list[dict[str, Any]]


class MutationScenarioListResponse(BaseModel):
    items: list[MutationScenarioOut]


class MutationRunResponse(BaseModel):
    original: AuditResult
    mutated: AuditResult
    added: list[Violation]
    resolved: list[Violation]
    risk_delta: int
    mutations_applied: list[str]
    explanation: list[str]
    duration_ms: float


# --------------------------------------------------------------- benchmark --

class BenchmarkRunRequest(BaseModel):
    n: int = Field(default=2000, ge=10, le=25000)
    seed: int = 42
    batch_sizes: list[int] = Field(default_factory=lambda: [100])
    concurrency_levels: list[int] = Field(default_factory=lambda: [16])
    modes: list[str] = Field(default_factory=lambda: ["sequential", "concurrent"])
    length_profile: str = "medium"


class BenchmarkConfigOut(BaseModel):
    mode: str
    batch_size: int
    concurrency: int
    total: int
    completed: int
    failed: int
    wall_ms: float
    throughput_cps: float
    avg_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float


class DetectionMetricsOut(BaseModel):
    tp: int
    fp: int
    fn: int
    tn: int
    precision: Optional[float] = None
    recall: Optional[float] = None
    fpr: Optional[float] = None
    fnr: Optional[float] = None


class BenchmarkRunResponse(BaseModel):
    id: str
    started_at: str
    duration_ms: float
    params: dict[str, Any]
    configurations: list[BenchmarkConfigOut]
    detection: DetectionMetricsOut
    policy_set_hash: str = ""
    registry_version: str = ""
    engine_version: str
    note: str


class BenchmarkHistoryResponse(BaseModel):
    items: list[dict[str, Any]]


# ------------------------------------------------------------------- stats --

class CategoryCount(BaseModel):
    category: str
    count: int


class SeverityCount(BaseModel):
    severity: str
    count: int


class TrendPoint(BaseModel):
    date: str
    total: int
    compliant: int
    compliance_rate: float


class StatsOverviewResponse(BaseModel):
    total_audits: int
    compliant: int
    non_compliant: int
    violations_total: int
    critical_violations: int
    compliance_rate: float
    avg_processing_ms: float
    p95_processing_ms: float
    distribution: list[CategoryCount]
    severity_distribution: list[SeverityCount]
    trend: list[TrendPoint]
    recent: list[dict[str, Any]]


class EngineInfoResponse(BaseModel):
    name: str
    engine_version: str
    registry_version: str
    invariant_count: int
    adversarial_count: int
