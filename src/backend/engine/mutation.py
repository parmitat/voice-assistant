"""Policy Mutation Testing Lab — engine-side, real re-execution.

A mutation is applied to a transcript (or to the policy set), then BOTH the
original and the mutated transcript are audited by the real engine — nothing
is simulated or precomputed. The result is an explainable diff.
"""

from __future__ import annotations

import copy
import re
import time
from engine.audit import audit_call
from engine.types import AuditResult, Policy

MUTATION_TYPES = ["replace_text", "remove_sentence", "append_to_agent_turn", "disable_policy"]


def apply_transcript_mutation(transcript: dict, mutation: dict) -> tuple[dict, str]:
    """Apply one transcript mutation; returns (new transcript, human note).
    Raises ValueError on a malformed mutation."""
    kind = mutation.get("type")
    t = copy.deepcopy(transcript)

    if kind == "replace_text":
        find, replace = mutation.get("find"), mutation.get("replace", "")
        if not find:
            raise ValueError("replace_text mutation requires 'find'")
        hits = 0
        for turn in t.get("turns", []):
            if find in turn.get("text", ""):
                turn["text"] = turn["text"].replace(find, replace)
                hits += 1
        return t, f"replace_text: replaced {hits} occurrence(s) of {find!r} with {replace!r}"

    if kind == "remove_sentence":
        find = mutation.get("find")
        if not find:
            raise ValueError("remove_sentence mutation requires 'find'")
        removed = 0
        for turn in t.get("turns", []):
            sentences = re.split(r"(?<=[.!?])\s+", turn.get("text", ""))
            kept = [s for s in sentences if find.lower() not in s.lower()]
            removed += len(sentences) - len(kept)
            turn["text"] = " ".join(kept).strip()
        # A turn emptied by the removal is dropped (an empty turn is invalid input).
        before = len(t.get("turns", []))
        t["turns"] = [turn for turn in t.get("turns", []) if turn.get("text", "").strip()]
        for i, turn in enumerate(t["turns"]):
            turn["index"] = i
        dropped = before - len(t["turns"])
        note = f"remove_sentence: removed {removed} sentence(s) containing {find!r}"
        return t, note + (f"; dropped {dropped} now-empty turn(s)" if dropped else "")

    if kind == "append_to_agent_turn":
        text = mutation.get("text", "")
        turn_index = mutation.get("turn_index")
        target = None
        for turn in t.get("turns", []):
            if turn.get("speaker") == "agent" and (turn_index is None or turn.get("index") == turn_index):
                target = turn
                if turn_index is not None:
                    break
        if target is None:
            raise ValueError("append_to_agent_turn: no matching agent turn")
        target["text"] = target.get("text", "") + text
        return t, f"append_to_agent_turn: appended {text!r} to agent turn {target.get('index')}"

    raise ValueError(f"unknown mutation type {kind!r}; expected one of {MUTATION_TYPES}")


def _violation_key(v: dict) -> tuple:
    return (v["policy_id"], v["evidence"]["kind"], v["evidence"]["turn_index"], v["evidence"]["text"])


def run_mutation(
    base_transcript: dict,
    mutations: list[dict],
    policies: list[Policy],
) -> dict:
    """Audit the base, apply the mutations, audit again with the SAME effective
    policy set, and diff the two real results."""
    started = time.perf_counter()

    disabled_ids = [m["policy_id"] for m in mutations if m.get("type") == "disable_policy" and m.get("policy_id")]
    effective = [p for p in policies if p.policy_id not in disabled_ids]

    working = copy.deepcopy(base_transcript)
    notes: list[str] = []
    for policy_id in disabled_ids:
        notes.append(f"disable_policy: policy {policy_id} was disabled for the mutated run")
    transcript_mutations = [m for m in mutations if m.get("type") != "disable_policy"]
    for mutation in transcript_mutations:
        working, note = apply_transcript_mutation(working, mutation)
        notes.append(note)

    # The ORIGINAL run always uses the full policy set; a disable_policy
    # mutation only affects the mutated run (otherwise nothing could differ).
    original: AuditResult = audit_call(base_transcript, policies)
    mutated: AuditResult = audit_call(working, effective)

    orig_map = {_violation_key(v.model_dump()): v for v in original.violations}
    mut_map = {_violation_key(v.model_dump()): v for v in mutated.violations}
    added = [v for k, v in mut_map.items() if k not in orig_map]
    resolved = [v for k, v in orig_map.items() if k not in mut_map]
    risk_delta = mutated.risk_score - original.risk_score

    explanation: list[str] = []
    for note in notes:
        explanation.append(note)
    for v in added:
        explanation.append(
            f"NEW violation {v.policy_id} ({v.severity.value}): {v.reason}"
        )
    for v in resolved:
        explanation.append(
            f"RESOLVED violation {v.policy_id}: no longer detected after the mutation — {v.reason}"
        )
    if not added and not resolved:
        explanation.append("No detection change — the mutation did not cross any policy threshold.")
    explanation.append(
        f"Risk score changed from {original.risk_score} to {mutated.risk_score} "
        f"(delta {risk_delta:+d}); category {original.risk_category} -> {mutated.risk_category}."
    )

    return {
        "original": original,
        "mutated": mutated,
        "added": added,
        "resolved": resolved,
        "risk_delta": risk_delta,
        "mutations_applied": notes,
        "explanation": explanation,
        "duration_ms": round((time.perf_counter() - started) * 1000, 3),
    }
