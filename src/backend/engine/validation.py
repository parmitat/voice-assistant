"""Structured input validation helpers.

`normalize_transcript` performs the authoritative validation; this module
exposes a convenience wrapper used by tests and API layers that want a
boolean/before-style check with a structured payload (invariant I9).
"""

from __future__ import annotations

from typing import Any

from engine.normalization import normalize_transcript
from engine.types import Transcript


def validate_transcript(raw: Any) -> Transcript:
    """Validate and normalize; raises `InputValidationError` with a structured
    `payload()` — `{code, issues: [{field, code, message}]}` — on bad input."""
    return normalize_transcript(raw)
