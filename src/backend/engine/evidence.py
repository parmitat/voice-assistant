"""Evidence construction and length-preserving PII masking.

Every violation must carry exact, safely-masked evidence (invariant I2).
Masking preserves string length so character offsets stay valid in the masked
display transcript — the UI highlights the precise span.
"""

from __future__ import annotations

import re

from engine.types import CallTurn, Evidence

CONTEXT_CHARS = 48

# Length-preserving PII patterns reused for display masking. Order matters:
# earlier matches claim their span and later patterns skip overlapping spans.
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("pan", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")),
    ("ssn", re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")),
    ("card16", re.compile(r"(?<!\d)\d{16}(?!\d)")),
    ("aadhaar", re.compile(r"(?<!\d)\d{4}[ -]?\d{4}[ -]?\d{4}(?!\d)")),
    ("account", re.compile(
        r"(?i)\b(?:a/c|acct|account|card|customer id|reference number|ref no\.?)\s*"
        r"(?:no\.?|number|#)?\s*[:\-]?\s*\d{6,18}\b")),
    ("phone", re.compile(r"(?<!\d)(?:\+?\d{1,3}[ .\-]?)?(?:\d[ .\-]?){8,12}\d(?!\d)")),
]


def mask_value(value: str, kind: str) -> str:
    """Length-preserving mask. Phone keeps its last 2 digits, other identifiers
    their last 4 characters; emails keep the first local character + domain."""
    if kind == "email" and "@" in value:
        local, _, domain = value.partition("@")
        if local:
            return local[0] + "*" * (len(local) - 1) + "@" + domain
        return value
    keep = 2 if kind == "phone" else 4
    if len(value) <= keep:
        return "*" * len(value)
    return "*" * (len(value) - keep) + value[-keep:]


def _masked_spans(text: str) -> list[tuple[int, int, str]]:
    """Find PII spans in `text`; returns (start, end, pattern_kind), skipping
    overlaps so a span is claimed by exactly one (highest-priority) pattern."""
    # Fast path (profiled hotspot): every PII pattern requires a digit, except
    # email which requires '@'. Text with neither cannot contain PII.
    if "@" not in text and not any(ch.isdigit() for ch in text):
        return []
    spans: list[tuple[int, int, str]] = []
    for kind, pattern in _PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.span()
            if start >= end:
                continue
            if any(s < end and start < e for s, e, _ in spans):
                continue
            spans.append((start, end, kind))
    return spans


def mask_text(text: str) -> str:
    """Return `text` with every detected PII span masked in place (length kept)."""
    if not text:
        return text
    spans = _masked_spans(text)
    if not spans:
        return text
    chars = list(text)
    for start, end, kind in spans:
        masked = mask_value(text[start:end], kind)
        for offset in range(start, end):
            chars[offset] = masked[offset - start]
    return "".join(chars)


def mask_turns(turns: list[CallTurn]) -> list[CallTurn]:
    """Display-safe copy of transcript turns: PII masked, structure untouched."""
    return [turn.model_copy(update={"text": mask_text(turn.text)}) for turn in turns]


def build_evidence(masked_turn_text: str, turn_index: int, start: int, end: int,
                   kind: str = "match") -> Evidence:
    """Build display-safe evidence from a span in the *masked* turn text."""
    ctx_start = max(0, start - CONTEXT_CHARS)
    ctx_end = min(len(masked_turn_text), end + CONTEXT_CHARS)
    snippet = masked_turn_text[ctx_start:ctx_end].strip()
    prefix = "…" if ctx_start > 0 else ""
    suffix = "…" if ctx_end < len(masked_turn_text) else ""
    return Evidence(
        text=f"{prefix}{snippet}{suffix}",
        turn_index=turn_index,
        start=start,
        end=end,
        kind=kind,
    )


def absence_evidence(description: str, turns_scanned: int) -> Evidence:
    """Evidence for a violation of absence (e.g. a mandatory disclosure that
    never appeared): explains exactly what was searched and where."""
    return Evidence(
        text=f"{description} — not found across {turns_scanned} agent turn(s)",
        turn_index=None,
        start=None,
        end=None,
        kind="absence",
    )
