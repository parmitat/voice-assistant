"""SentinelTrace audit engine — pure, deterministic, database-independent.

The engine can be imported and executed with zero infrastructure: tests,
benchmarks and CLIs run the exact code the API serves.
"""

from engine.errors import EngineError, InputValidationError, PolicyConfigError
from engine.types import (
    ENGINE_VERSION,
    AuditResult,
    BatchReport,
    Policy,
    Severity,
    Transcript,
    Violation,
)
from engine.policies import DEFAULT_POLICIES, POLICY_CATEGORIES, default_registry, validate_policy_rule
from engine.audit import audit_call
from engine.batch import process_batch

__all__ = [
    "ENGINE_VERSION",
    "AuditResult",
    "BatchReport",
    "DEFAULT_POLICIES",
    "EngineError",
    "InputValidationError",
    "POLICY_CATEGORIES",
    "Policy",
    "PolicyConfigError",
    "Severity",
    "Transcript",
    "Violation",
    "audit_call",
    "default_registry",
    "process_batch",
    "validate_policy_rule",
]
