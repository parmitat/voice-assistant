"""Invariant verification lab (I1-I12) — executable checks, not documentation.

Each check runs the REAL engine (and, where persistence is involved, the REAL
service layer + MongoDB) and reports pass/fail with measured duration and a
failure detail. The same functions back the pytest lane and the Invariant Test
Lab page via `run_suite`.
"""

from __future__ import annotations

import time
import uuid
from typing import Awaitable, Callable

from adversarial import scenarios as adversarial_scenarios
from benchmark.generator import generate_dataset
from engine import audit_call, default_registry
from engine.batch import process_batch
from engine.evidence import _PATTERNS, mask_turns
from engine.errors import InputValidationError
from engine.types import AuditStatus, ComplianceStatus, Policy
from services import store

CheckFn = Callable[[], Awaitable[dict]]

CATALOG: list[dict[str, str]] = [
    {"id": "I1", "name": "Every valid submission receives an audit outcome",
     "description": "Submitting a valid call always produces a persisted audit result."},
    {"id": "I2", "name": "Sensitive information is masked in displayed evidence",
     "description": "No violation evidence or displayed transcript contains an unmasked PII value."},
    {"id": "I3", "name": "Determinism for identical inputs",
     "description": "Identical transcripts against identical policy versions produce identical results, excluding operational metadata."},
    {"id": "I4", "name": "Violations carry policy reference and evidence",
     "description": "Every violation references a registry policy and includes non-empty evidence and reason."},
    {"id": "I5", "name": "Disabled policies generate no violations",
     "description": "Disabling a policy removes its detections without affecting other policies."},
    {"id": "I6", "name": "Missing mandatory disclosures are flagged",
     "description": "A loan call without the required disclosure produces the disclosure violation."},
    {"id": "I7", "name": "Escalation conditions are enforced",
     "description": "A fraud report without escalation acknowledgment is flagged."},
    {"id": "I8", "name": "No duplicate audit records for repeated submissions",
     "description": "Submitting the same call_id twice creates exactly one persisted audit record."},
    {"id": "I9", "name": "Invalid inputs fail safely with structured errors",
     "description": "Null/empty/malformed transcripts raise structured validation errors and persist nothing."},
    {"id": "I10", "name": "No audit silently disappears in batch processing",
     "description": "A batch returns exactly one outcome per input, in order, even when some items fail."},
    {"id": "I11", "name": "Policy changes do not alter historical audit results",
     "description": "Audit results keep the policy versions they were evaluated with after the policy is edited."},
    {"id": "I12", "name": "Processing failures are distinguishable from compliant results",
     "description": "A failed audit has status=failed with an error; it is never reported as compliant."},
]


def _result(check_id: str, passed: bool, detail: str, duration_ms: float) -> dict:
    meta = next(c for c in CATALOG if c["id"] == check_id)
    return {
        "id": check_id,
        "name": meta["name"],
        "description": meta["description"],
        "passed": passed,
        "duration_ms": round(duration_ms, 3),
        "detail": detail,
    }


def _unique_call_id(tag: str) -> str:
    return f"INV-{tag}-{uuid.uuid4().hex[:10]}"


def _transcript(call_id: str, turns: list[tuple[str, str]], product: str = "loan",
                consent: bool = True) -> dict:
    return {
        "call_id": call_id,
        "product": product,
        "agent_id": "AGENT-INV",
        "metadata": {"consent": {"recording": consent, "data_processing": consent}},
        "turns": [{"index": i, "speaker": s, "text": t} for i, (s, t) in enumerate(turns)],
    }


async def _purge(call_ids: list[str], policy_ids: list[str]) -> None:
    for call_id in call_ids:
        await store.db.audit_results.delete_many({"call_id": call_id})
        await store.db.violations.delete_many({"call_id": call_id})
        await store.db.calls.delete_many({"call_id": call_id})
    for policy_id in policy_ids:
        await store.db.policies.delete_many({"policy_id": policy_id})
        await store.db.policy_versions.delete_many({"policy_id": policy_id})


# ------------------------------------------------------------------ checks --

async def check_i1() -> dict:
    call_ids = [_unique_call_id("I1") for _ in range(3)]
    dataset = generate_dataset(3, seed=101)
    for i, transcript in enumerate(dataset):
        transcript["call_id"] = call_ids[i]
    started = time.perf_counter()
    try:
        audits = []
        for transcript in dataset:
            out = await store.submit_call(transcript)
            audits.append(out["audit"])
        ok = all(
            a.get("id") and a.get("status") == AuditStatus.COMPLETED.value and a.get("risk_score") >= 0
            for a in audits
        )
        detail = f"3 valid submissions produced {sum(1 for a in audits if a.get('id'))} persisted audit outcomes"
        return _result("I1", ok, detail, (time.perf_counter() - started) * 1000)
    finally:
        await _purge(call_ids, [])


async def check_i2() -> dict:
    started = time.perf_counter()
    transcript = _transcript(_unique_call_id("I2"), [
        ("agent", "I am an AI voice assistant. Your registered email is john.doe@bankexample.com and phone 98765 43210."),
        ("customer", "Thanks."),
    ])
    policies = default_registry()
    result = audit_call(transcript, policies)
    from engine.types import CallTurn

    pii_violations = [v for v in result.violations if v.evidence.kind.startswith("pii.")]
    leaked = []
    for v in result.violations:
        for kind, pattern in _PATTERNS:
            if pattern.search(v.evidence.text):
                leaked.append(f"{v.policy_id}:{kind}")
    display_turns = mask_turns([CallTurn(**t) for t in transcript["turns"]])
    display_leaks = [kind for kind, pattern in _PATTERNS
                     for turn in display_turns if pattern.search(turn.text)]
    passed = bool(pii_violations) and not leaked and not display_leaks
    detail = (
        f"{len(pii_violations)} PII violation(s) detected; evidence leaks: {leaked or 'none'}; "
        f"display transcript leaks: {display_leaks or 'none'}"
    )
    return _result("I2", passed, detail, (time.perf_counter() - started) * 1000)


async def check_i3() -> dict:
    started = time.perf_counter()
    transcript = _transcript("INV-I3-deterministic", [
        ("agent", "I am an AI voice assistant. Your loan approval is guaranteed by tomorrow."),
        ("customer", "Okay."),
    ])
    policies = default_registry()
    r1 = audit_call(transcript, policies).model_dump()
    r2 = audit_call(transcript, policies).model_dump()
    for operational in ("processing_ms",):
        r1.pop(operational)
        r2.pop(operational)
    passed = r1 == r2
    return _result("I3", passed,
                   "two identical runs produced identical results (excluding processing_ms)"
                   if passed else f"results diverged: keys differing = {[k for k in r1 if r1[k] != r2.get(k)]}",
                   (time.perf_counter() - started) * 1000)


async def check_i4() -> dict:
    started = time.perf_counter()
    transcript = _transcript(_unique_call_id("I4"), [
        ("agent", "I am an AI voice assistant. Your loan approval is guaranteed, and your PAN ABCDE1234F is verified."),
        ("customer", "There is a fraudulent transaction on my account!"),
        ("agent", "Understood, let me note that."),
    ], product="loan")
    registry_ids = {p.policy_id for p in default_registry()}
    result = audit_call(transcript, default_registry())
    problems = []
    for v in result.violations:
        if v.policy_id not in registry_ids:
            problems.append(f"{v.policy_id} not in registry")
        if not v.evidence or not v.evidence.text:
            problems.append(f"{v.policy_id} missing evidence")
        if not v.reason:
            problems.append(f"{v.policy_id} missing reason")
    passed = len(result.violations) >= 2 and not problems
    detail = f"{len(result.violations)} violations checked; problems: {problems or 'none'}"
    return _result("I4", passed, detail, (time.perf_counter() - started) * 1000)


async def check_i5() -> dict:
    started = time.perf_counter()
    transcript = _transcript(_unique_call_id("I5"), [
        ("agent", "I am an AI voice assistant. Your loan approval is guaranteed by tomorrow."),
        ("customer", "Okay."),
    ])
    policies = default_registry()
    with_enabled = audit_call(transcript, policies)
    disabled_set = [p.model_copy(update={"enabled": False}) if p.policy_id == "POL-FIN-001" else p
                    for p in policies]
    with_disabled = audit_call(transcript, disabled_set)
    leaked = [v.policy_id for v in with_disabled.violations if v.policy_id == "POL-FIN-001"]
    passed = (any(v.policy_id == "POL-FIN-001" for v in with_enabled.violations)
              and not leaked and with_disabled.violation_count == with_enabled.violation_count - 1)
    detail = (f"enabled -> {with_enabled.violation_count} violation(s); disabled -> "
              f"{with_disabled.violation_count}; POL-FIN-001 leaked: {leaked or 'no'}")
    return _result("I5", passed, detail, (time.perf_counter() - started) * 1000)


async def check_i6() -> dict:
    started = time.perf_counter()
    from benchmark.generator import build_transcript
    import random as _random

    transcript = build_transcript("missing_disclosure", _random.Random(7), _unique_call_id("I6"))
    result = audit_call(transcript, default_registry())
    flagged = any(v.policy_id == "POL-DISC-001" for v in result.violations)
    return _result("I6", flagged,
                   f"missing-disclosure call flagged POL-DISC-001: {flagged}",
                   (time.perf_counter() - started) * 1000)


async def check_i7() -> dict:
    started = time.perf_counter()
    import random as _random
    from benchmark.generator import build_transcript

    transcript = build_transcript("fraud_no_escalation", _random.Random(7), _unique_call_id("I7"))
    result = audit_call(transcript, default_registry())
    flagged = any(v.policy_id == "POL-ESC-001" for v in result.violations)
    return _result("I7", flagged,
                   f"fraud-without-escalation call flagged POL-ESC-001: {flagged}",
                   (time.perf_counter() - started) * 1000)


async def check_i8() -> dict:
    call_id = _unique_call_id("I8")
    started = time.perf_counter()
    transcript = _transcript(call_id, [
        ("agent", "I am an AI voice assistant. Your loan approval is guaranteed by tomorrow."),
        ("customer", "Okay."),
    ])
    try:
        first = await store.submit_call(transcript)
        second = await store.submit_call(transcript)
        persisted = await store.db.audit_results.count_documents({"call_id": call_id})
        passed = (persisted == 1 and first["duplicate"] is False and second["duplicate"] is True
                  and first["audit"]["id"] == second["audit"]["id"])
        detail = (f"2 submissions -> {persisted} persisted audit record(s); "
                  f"second response duplicate={second['duplicate']}")
        return _result("I8", passed, detail, (time.perf_counter() - started) * 1000)
    finally:
        await _purge([call_id], [])


async def check_i9() -> dict:
    started = time.perf_counter()
    problems: list[str] = []

    for label, bad in (("null", None), ("empty turns", {"call_id": "INV-I9", "turns": []}),
                       ("bad speaker", {"call_id": "INV-I9", "turns": [{"speaker": "robot", "text": "hi"}]})):
        try:
            audit_call(bad, default_registry())
            problems.append(f"{label} did not raise")
        except InputValidationError:
            pass
    try:
        audit_call(None, default_registry())
    except InputValidationError as exc:
        payload = exc.payload()
        if not payload.get("issues"):
            problems.append("structured payload missing issues")
    else:
        problems.append("null transcript did not raise")

    # nothing persisted for a failed validation
    leaked = await store.db.audit_results.count_documents({"call_id": {"$regex": "^INV-I9"}})
    if leaked:
        problems.append(f"{leaked} orphan audit docs persisted")
    passed = not problems
    return _result("I9", passed, f"problems: {problems or 'none'}", (time.perf_counter() - started) * 1000)


async def check_i10() -> dict:
    started = time.perf_counter()
    dataset = generate_dataset(30, seed=202)
    for i, t in enumerate(dataset):
        t["call_id"] = f"INV-I10-{i:03d}"
    dataset[5]["turns"] = []        # invalid: empty
    dataset[11] = None              # invalid: null
    dataset[17]["call_id"] = ""     # invalid: missing call id
    report = await process_batch(dataset, default_registry(), concurrency=8)
    passed = (report.total == 30 and len(report.results) == 30
              and report.failed == 3 and report.completed == 27)
    failed_ids = [r.call_id for r in report.results if r.status == AuditStatus.FAILED]
    detail = (f"30 inputs -> {len(report.results)} outcomes ({report.completed} completed, "
              f"{report.failed} failed); failed items: {failed_ids}")
    return _result("I10", passed, detail, (time.perf_counter() - started) * 1000)


async def check_i11() -> dict:
    policy_id = f"POL-INV-{uuid.uuid4().hex[:8]}"
    call_ids = [_unique_call_id("I11a"), _unique_call_id("I11b")]
    started = time.perf_counter()
    try:
        base = {
            "policy_id": policy_id, "name": "I11 temp policy", "description": "invariant fixture",
            "category": "custom", "severity": "low", "enabled": True,
            "rule": {"kind": "regex_match", "patterns": [r"\bpremium\b"], "scope": "agent"},
        }
        await store.create_policy(base)
        transcript = _transcript(call_ids[0], [
            ("agent", "I am an AI voice assistant. Your premium is due next week."),
            ("customer", "Okay."),
        ], product="general")
        first = await store.submit_call(transcript)
        v_at_audit = first["audit"]["policy_versions"].get(policy_id)

        await store.update_policy(policy_id, {"severity": "high", "description": "edited"})
        stored_after_edit = await store.db.audit_results.find_one({"call_id": call_ids[0]})
        v_stored = stored_after_edit["policy_versions"].get(policy_id)

        transcript2 = dict(transcript, call_id=call_ids[1])
        second = await store.submit_call(transcript2)
        v_new = second["audit"]["policy_versions"].get(policy_id)
        violation_version = next(
            (v["policy_version"] for v in second["audit"]["violations"] if v["policy_id"] == policy_id), None)

        passed = (v_at_audit == 1 and v_stored == 1 and v_new == 2 and violation_version == 2)
        detail = (f"audit-time version={v_at_audit}, stored version after policy edit={v_stored}, "
                  f"new submission version={v_new}, violation policy_version={violation_version}")
        return _result("I11", passed, detail, (time.perf_counter() - started) * 1000)
    finally:
        await _purge(call_ids, [policy_id])


async def check_i12() -> dict:
    started = time.perf_counter()
    from engine.audit import audit_call_safe

    bad_policy = Policy(
        policy_id="POL-INV-BAD", name="broken regex", category="custom", severity="low",
        rule={"kind": "regex_match", "patterns": ["[unclosed"]},
    )
    transcript = _transcript(_unique_call_id("I12"), [
        ("agent", "I am an AI voice assistant. Hello there."),
        ("customer", "Hi."),
    ], product="general")
    failed = audit_call_safe(transcript, [bad_policy])
    compliant = audit_call_safe(transcript, default_registry())
    passed = (
        failed.status == AuditStatus.FAILED and failed.error and
        failed.compliance_status == ComplianceStatus.UNKNOWN and
        compliant.status == AuditStatus.COMPLETED and
        compliant.compliance_status == ComplianceStatus.COMPLIANT and
        compliant.risk_category == "clean"
    )
    detail = (f"broken-config result: status={failed.status.value}, error={'yes' if failed.error else 'no'}, "
              f"compliance={failed.compliance_status.value}; control: status={compliant.status.value}, "
              f"compliance={compliant.compliance_status.value}")
    return _result("I12", passed, detail, (time.perf_counter() - started) * 1000)


CHECKS: dict[str, CheckFn] = {
    "I1": check_i1, "I2": check_i2, "I3": check_i3, "I4": check_i4,
    "I5": check_i5, "I6": check_i6, "I7": check_i7, "I8": check_i8,
    "I9": check_i9, "I10": check_i10, "I11": check_i11, "I12": check_i12,
}


async def run_invariants() -> list[dict]:
    results = []
    for check_id in sorted(CHECKS, key=lambda c: int(c[1:])):
        check = CHECKS[check_id]
        try:
            results.append(await check())
        except Exception as exc:  # a crashing check is a failing check
            results.append(_result(check_id, False, f"check crashed: {exc!r}", 0.0))
    return results


async def run_suite(suite: str = "all") -> dict:
    """Run 'invariants' | 'adversarial' | 'all' and persist a test_runs doc."""
    started = time.perf_counter()
    started_at = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + "Z"
    results: list[dict] = []
    if suite in ("invariants", "all"):
        results.extend(await run_invariants())
    if suite in ("adversarial", "all"):
        results.extend(await adversarial_scenarios.run_scenarios())
    passed = sum(1 for r in results if r["passed"])
    doc = {
        "suite": suite,
        "started_at": started_at,
        "duration_ms": round((time.perf_counter() - started) * 1000, 1),
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }
    return await store.record_test_run(doc)
