"""Transcript normalization — deterministic canonicalization before detection.

Defeats low-effort evasion (zero-width characters, irregular whitespace) and
coerces loose speaker labels so detectors can reliably separate agent speech
from customer speech.
"""

from __future__ import annotations

import re
from typing import Any, Optional

from engine.errors import InputValidationError, ValidationIssue
from engine.types import CallTurn, Speaker, Transcript

# Invisible characters used to evade naive pattern matching.
_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff\u00ad]")
# Tabs, NBSP and other odd spaces collapse to a single ASCII space.
_WHITESPACE_RE = re.compile(r"[ \t\u00a0\u2000-\u200a]+")

_SPEAKER_ALIASES: dict[str, Speaker] = {
    "agent": Speaker.AGENT,
    "bot": Speaker.AGENT,
    "assistant": Speaker.AGENT,
    "ai": Speaker.AGENT,
    "customer": Speaker.CUSTOMER,
    "user": Speaker.CUSTOMER,
    "caller": Speaker.CUSTOMER,
    "client": Speaker.CUSTOMER,
    "system": Speaker.SYSTEM,
    "event": Speaker.SYSTEM,
}

MAX_TURNS = 2000
MAX_TURN_CHARS = 100_000


def normalize_text(text: str) -> str:
    return _WHITESPACE_RE.sub(" ", _ZERO_WIDTH_RE.sub("", text)).strip()


def _coerce_speaker(raw: Any) -> Optional[Speaker]:
    if isinstance(raw, Speaker):
        return raw
    if isinstance(raw, str):
        return _SPEAKER_ALIASES.get(raw.strip().lower())
    return None


def normalize_turns(raw_turns: list[Any]) -> list[CallTurn]:
    turns: list[CallTurn] = []
    for i, raw in enumerate(raw_turns):
        if not isinstance(raw, dict):
            raise InputValidationError([ValidationIssue(
                field=f"turns[{i}]", code="invalid_type",
                message="each turn must be an object with speaker and text")])
        speaker = _coerce_speaker(raw.get("speaker"))
        text = raw.get("text")
        if speaker is None:
            raise InputValidationError([ValidationIssue(
                field=f"turns[{i}].speaker", code="invalid_speaker",
                message=f"unknown speaker {raw.get('speaker')!r}; expected one of "
                        f"{sorted(_SPEAKER_ALIASES)})")])
        if not isinstance(text, str) or not text.strip():
            raise InputValidationError([ValidationIssue(
                field=f"turns[{i}].text", code="missing_text",
                message="turn text must be a non-empty string")])
        turns.append(CallTurn(
            index=i,
            speaker=speaker,
            text=normalize_text(text)[:MAX_TURN_CHARS],
        ))
    return turns


def normalize_transcript(raw: Any, metadata: dict[str, Any] | None = None) -> Transcript:
    """Canonicalize a raw transcript payload. Raises `InputValidationError` on
    structurally invalid input (never returns a half-formed Transcript)."""
    if raw is None:
        raise InputValidationError([ValidationIssue(
            field="transcript", code="null_transcript", message="transcript is required")])
    if not isinstance(raw, dict):
        raise InputValidationError([ValidationIssue(
            field="transcript", code="invalid_type", message="transcript must be an object")])
    if isinstance(raw, Transcript):
        transcript = raw
    else:
        call_id = raw.get("call_id")
        if not isinstance(call_id, str) or not call_id.strip():
            raise InputValidationError([ValidationIssue(
                field="call_id", code="missing_call_id",
                message="call_id must be a non-empty string")])
        turns_raw = raw.get("turns")
        if not isinstance(turns_raw, list) or len(turns_raw) == 0:
            raise InputValidationError([ValidationIssue(
                field="turns", code="empty_transcript",
                message="turns must be a non-empty list")])
        if len(turns_raw) > MAX_TURNS:
            raise InputValidationError([ValidationIssue(
                field="turns", code="too_many_turns",
                message=f"turns exceeds the maximum of {MAX_TURNS}")])
        turns = normalize_turns(turns_raw)
        product = raw.get("product")
        transcript = Transcript(
            call_id=call_id.strip(),
            turns=turns,
            agent_id=raw.get("agent_id") if isinstance(raw.get("agent_id"), str) else None,
            product=product if isinstance(product, str) and product else "general",
            language=raw.get("language") if isinstance(raw.get("language"), str) and raw.get("language") else "en",
            metadata=raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {},
        )
    if metadata:
        merged = dict(transcript.metadata)
        merged.update(metadata)
        transcript = transcript.model_copy(update={"metadata": merged})
    return transcript
