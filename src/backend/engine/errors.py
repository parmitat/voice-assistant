"""Core engine exceptions.

The engine never swallows errors: input problems raise `InputValidationError`
(structured, HTTP-mappable) and detector/policy problems raise `EngineError`,
which callers convert into a *failed* audit result so that a processing failure
is never indistinguishable from a compliant one (invariant I12).
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class InputValidationError(Exception):
    """Raised when a transcript fails structured validation (invariant I9)."""

    def __init__(self, issues: list["ValidationIssue"]) -> None:
        self.issues = issues
        super().__init__(f"transcript validation failed with {len(issues)} issue(s)")

    def payload(self) -> dict[str, Any]:
        return {
            "code": "validation_failed",
            "issues": [issue.model_dump() for issue in self.issues],
        }


class ValidationIssue(BaseModel):
    field: str
    code: str
    message: str


class EngineError(Exception):
    """An unexpected, engine-level processing failure for a specific call."""


class PolicyConfigError(EngineError):
    """A policy rule is contradictory or malformed (bad regex, unknown keys)."""


class UnknownPolicyCategory(PolicyConfigError):
    """A policy declares a category no detector is registered for."""
