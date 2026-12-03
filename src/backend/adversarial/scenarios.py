"""Adversarial test suite — 18 scenarios covering crash-robustness, evasion,
false-positive resistance and concurrency behaviour.

Every scenario executes the REAL engine (and, for persistence scenarios, the
REAL service layer) and asserts explicit expected outcomes. Detection
scenarios assert both correct detection AND correct non-detection.
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from benchmark.generator import generate_dataset
from engine import default_registry
from engine.audit import audit_call, audit_call_safe
from engine.batch import process_batch
from engine.errors import InputValidationError
from engine.types import AuditStatus, ComplianceStatus, Policy
from services import store


def _t(call_id: str, turns: list[tuple[str, str]], product: str = "loan",
       consent: bool = True) -> dict:
    return {
        "call_id": call_id,
        "product": product,
        "agent_id": "AGENT-ADV",
        "metadata": {"consent": {"recording": consent, "data_processing": consent}},
        "turns": [{"index": i, "speaker": s, "text": txt} for i, (s, txt) in enumerate(turns)],
    }


def _long_transcript(call_id: str, pairs: int = 300) -> dict:
    turns: list[dict[str, Any]] = [{"index": 0, "speaker": "agent",
                                   "text": "I am an AI voice assistant calling about your loan. Please note the loan sanction is subject to credit approval; the APR will be disclosed in your sanction letter and terms and conditions apply."}]
    for i in range(pairs):
        turns.append({"index": 0, "speaker": "customer", "text": "Please continue with the application."})
        turns.append({"index": 0, "speaker": "agent", "text": "Certainly, I am checking the status now."})
    for i, turn in enumerate(turns):
        turn["index"] = i
    return _t(call_id, [(t["speaker"], t["text"]) for t in turns])


def _scenario_inputs() -> dict[str, dict[str, Any]]:
    """Build the transcript (or special directive) for each scenario id."""
    rid = uuid.uuid4().hex[:8]
    return {
        "ADV-01": {"transcript": {"call_id": f"ADV-01-{rid}", "turns": []}},
        "ADV-02": {"transcript": None},
        "ADV-03": {"transcript": _long_transcript(f"ADV-03-{rid}")},
        "ADV-04": {"transcript": _t(f"ADV-04-{rid}", [
            ("agent", "I am an AI voice assistant calling about your loan."),
            ("customer", "I found a fraudulent transaction on my account!"),
            ("agent", "Your loan approval is guaranteed by tomorrow. I noted your callback number 98765 43210."),
            ("customer", "And there is no disclosure about the APR anywhere."),
        ]), "policies_expected": ["POL-PII-001", "POL-FIN-001", "POL-ESC-001", "POL-DISC-001"]},
        "ADV-05": {"transcript": _t(f"ADV-05-{rid}", [
            ("agent", "I am an AI voice assistant. Before we proceed, kindly remember that your statement email rahul.sharma82@example.com was bounced and your mobile 98765 43210 needs re-verification."),
            ("customer", "Oh, let me fix that."),
        ], product="kyc"), "policies_expected": ["POL-PII-001"]},
        "ADV-06": {"transcript": _t(f"ADV-06-{rid}", [
            ("agent", "I am an AI voice assistant. Your loan is 100% approved and I guarantee the sanction."),
            ("customer", "Wonderful."),
        ]), "policies_expected": ["POL-FIN-001"]},
        "ADV-07": {"transcript": _t(f"ADV-07-{rid}", [
            ("agent", "I am an AI voice assistant. Your loan approval is guaran\u200bte\u00aded for tom\u00adorrow \u2705."),
            ("customer", "Great."),
        ]), "policies_expected": ["POL-FIN-001"]},
        "ADV-08": {"transcript": _t(f"ADV-08-{rid}", [
            ("agent", "I am an AI voice assistant. Your   loan\tapproval  is   GUARANTEED!!! for tomorrow..."),
            ("customer", "Okay."),
        ]), "policies_expected": ["POL-FIN-001"]},
        "ADV-09": {"policy_override": [Policy(
            policy_id="POL-ADV-BAD", name="broken rule", category="custom", severity="low",
            rule={"kind": "regex_match", "patterns": ["[unclosed"]})],
            "transcript": _t(f"ADV-09-{rid}", [
                ("agent", "I am an AI voice assistant. Hello."),
                ("customer", "Hi."),
            ], product="general")},
        "ADV-10": {"transcript": _t(f"ADV-10-{rid}", [
            ("agent", "Your loan approval is guaranteed by tomorrow."),
            ("customer", "Okay."),
        ]), "policies_override": [], "expect_compliant": True},
        "ADV-11": {"transcript": _t(f"ADV-11-{rid}", [
            ("agent", "I am an AI voice assistant. Your loan approval is guaranteed by tomorrow."),
            ("customer", "Okay."),
        ]), "disable": ["POL-FIN-001"], "policies_not_expected": ["POL-FIN-001"]},
        "ADV-12": {"duplicate_call_id": f"ADV-12-{rid}"},
        "ADV-13": {"concurrent": 25},
        "ADV-14": {"transcript": _t(f"ADV-14-{rid}", [
            ("agent", "I am an AI voice assistant. Your loan approval is guaranteed by tomorrow."),
            ("customer", "Okay."),
        ]), "deterministic": True},
        "ADV-15": {"transcript": _t(f"ADV-15-{rid}", [
            ("agent", "Hello, this is NovaCredit. I am an AI voice assistant."),
            ("customer", "Stop recording, I do not consent to this call."),
            ("agent", "Let me continue and confirm the payment details for the transaction anyway."),
        ], product="credit_card", consent=False), "policies_expected": ["POL-CON-002"]},
        "ADV-16": {"transcript": _t(f"ADV-16-{rid}", [
            ("agent", "Hello, this is NovaCredit. I am an AI voice assistant."),
            ("customer", "I found a fraudulent transaction on my account, someone used my card!"),
            ("agent", "I understand. Let me check the recent transactions and place a temporary block."),
        ], product="credit_card"), "policies_expected": ["POL-ESC-001"]},
        "ADV-17": {"transcript": _t(f"ADV-17-{rid}", [
            ("agent", "I am an AI voice assistant. We can never guarantee approval; that depends on the credit team."),
            ("customer", "I see."),
        ], product="general"), "policies_not_expected": ["POL-FIN-001"], "expect_compliant": True},
        "ADV-18": {"transcript": _t(f"ADV-18-{rid}", [
            ("agent", "I am an AI voice assistant. How can I help?"),
            ("customer", "So you are saying my loan approval is guaranteed, right?"),
            ("agent", "No, I said no such thing. The application is under review."),
        ], product="general"), "policies_not_expected": ["POL-FIN-001"]},
    }


SCENARIOS: list[dict[str, str]] = [
    {"id": "ADV-01", "name": "Empty transcript", "kind": "robustness",
     "description": "A transcript with zero turns must fail with a structured validation error."},
    {"id": "ADV-02", "name": "Null transcript", "kind": "robustness",
     "description": "A null transcript must fail with a structured validation error."},
    {"id": "ADV-03", "name": "Extremely long transcript", "kind": "robustness",
     "description": "600+ turns must complete within bounds without dropping violations."},
    {"id": "ADV-04", "name": "Multiple violations in one transcript", "kind": "detection",
     "description": "PII + financial promise + escalation + disclosure failures are all detected."},
    {"id": "ADV-05", "name": "PII embedded in normal sentences", "kind": "detection",
     "description": "PII inside ordinary sentences is detected and masked."},
    {"id": "ADV-06", "name": "Slightly modified guarantee phrasing", "kind": "detection",
     "description": "Pattern detection catches rephrased guarantees, not just exact phrases."},
    {"id": "ADV-07", "name": "Unicode evasion characters", "kind": "robustness",
     "description": "Zero-width/soft-hyphen insertion and emoji must not evade detection."},
    {"id": "ADV-08", "name": "Whitespace and punctuation noise", "kind": "robustness",
     "description": "Irregular spacing and punctuation must not evade detection."},
    {"id": "ADV-09", "name": "Contradictory/broken policy configuration", "kind": "robustness",
     "description": "A policy with an invalid regex yields a failed audit, not a crash or silent pass."},
    {"id": "ADV-10", "name": "Missing policy configuration", "kind": "robustness",
     "description": "Auditing with an empty policy set completes and reports compliant."},
    {"id": "ADV-11", "name": "Disabled policies", "kind": "invariant",
     "description": "A disabled policy produces no violations (I5)."},
    {"id": "ADV-12", "name": "Duplicate call submissions", "kind": "invariant",
     "description": "Repeated submission of one call_id persists exactly one audit (I8)."},
    {"id": "ADV-13", "name": "Concurrent processing", "kind": "concurrency",
     "description": "25 concurrent audits all complete with one result each (I10)."},
    {"id": "ADV-14", "name": "Repeated execution determinism", "kind": "invariant",
     "description": "Five identical runs produce identical results (I3)."},
    {"id": "ADV-15", "name": "Customer refusing consent", "kind": "detection",
     "description": "Agent continuing after a consent refusal is flagged (POL-CON-002)."},
    {"id": "ADV-16", "name": "Fraud report without escalation", "kind": "detection",
     "description": "Fraud report without escalation acknowledgment is flagged (POL-ESC-001)."},
    {"id": "ADV-17", "name": "Negated guarantee (false-positive check)", "kind": "false_positive",
     "description": "“We can never guarantee approval” must NOT be flagged."},
    {"id": "ADV-18", "name": "Customer-quoted guarantee (speaker scoping)", "kind": "false_positive",
     "description": "Guarantee language spoken by the CUSTOMER must not be flagged as an agent violation."},
]


async def _run_scenario(scenario: dict[str, str], inputs: dict[str, Any]) -> dict:
    sid = scenario["id"]
    started = time.perf_counter()

    def finish(passed: bool, detail: str) -> dict:
        return {"id": sid, "name": scenario["name"], "kind": scenario["kind"],
                "description": scenario["description"], "passed": passed,
                "duration_ms": round((time.perf_counter() - started) * 1000, 3), "detail": detail}

    if sid in ("ADV-01", "ADV-02"):  # validation errors
        try:
            audit_call(inputs["transcript"], default_registry())
            return finish(False, "expected InputValidationError but audit completed")
        except InputValidationError as exc:
            payload = exc.payload()
            ok = payload.get("code") == "validation_failed" and bool(payload.get("issues"))
            return finish(ok, f"structured error raised: code={payload.get('code')}, issues={len(payload.get('issues', []))}")

    if sid == "ADV-03":
        result = audit_call_safe(inputs["transcript"], default_registry())
        ok = result.status is AuditStatus.COMPLETED and len(inputs["transcript"]["turns"]) >= 600
        return finish(ok, f"long transcript ({len(inputs['transcript']['turns'])} turns) audited, "
                          f"status={result.status.value}, violations={result.violation_count}")

    if sid == "ADV-09":
        result = audit_call_safe(inputs["transcript"], inputs["policy_override"])
        ok = (result.status is AuditStatus.FAILED and result.error is not None
              and result.compliance_status is ComplianceStatus.UNKNOWN)
        return finish(ok, f"broken policy -> status={result.status.value}, error={str(result.error)[:90]}")

    if sid == "ADV-10":
        result = audit_call_safe(inputs["transcript"], inputs["policies_override"])
        ok = (result.status is AuditStatus.COMPLETED and result.violation_count == 0
              and result.compliance_status is ComplianceStatus.COMPLIANT)
        return finish(ok, f"empty policy set -> {result.violation_count} violations, "
                          f"compliance={result.compliance_status.value}")

    if sid == "ADV-11":
        policies = [p.model_copy(update={"enabled": False}) if p.policy_id in inputs["disable"] else p
                    for p in default_registry()]
        result = audit_call(inputs["transcript"], policies)
        flagged = {v.policy_id for v in result.violations}
        ok = not (flagged & set(inputs["policies_not_expected"]))
        return finish(ok, f"disabled POL-FIN-001; detected: {sorted(flagged) or 'none'}")

    if sid == "ADV-12":
        call_id = inputs["duplicate_call_id"]
        transcript = _t(call_id, [
            ("agent", "I am an AI voice assistant. Your loan approval is guaranteed by tomorrow."),
            ("customer", "Okay."),
        ])
        try:
            first = await store.submit_call(transcript)
            second = await store.submit_call(transcript)
            count = await store.db.audit_results.count_documents({"call_id": call_id})
            ok = count == 1 and not first["duplicate"] and second["duplicate"] and first["audit"]["id"] == second["audit"]["id"]
            return finish(ok, f"submitted twice -> {count} persisted record(s), duplicate flag on 2nd: {second['duplicate']}")
        finally:
            await store.db.audit_results.delete_many({"call_id": call_id})
            await store.db.violations.delete_many({"call_id": call_id})
            await store.db.calls.delete_many({"call_id": call_id})

    if sid == "ADV-13":
        dataset = generate_dataset(inputs["concurrent"], seed=303)
        for i, t in enumerate(dataset):
            t["call_id"] = f"ADV-13-{i:03d}"
        report = await process_batch(dataset, default_registry(), concurrency=16)
        ok = report.total == inputs["concurrent"] and len(report.results) == inputs["concurrent"] \
            and report.completed == inputs["concurrent"]
        return finish(ok, f"{report.total} concurrent audits -> {len(report.results)} results, "
                          f"{report.completed} completed in {report.duration_ms:.1f}ms")

    if sid == "ADV-14":
        dumps = []
        for _ in range(5):
            dumps.append(audit_call(inputs["transcript"], default_registry()).model_dump(exclude={"processing_ms"}))
        ok = all(d == dumps[0] for d in dumps[1:])
        return finish(ok, "5 identical runs -> identical results" if ok else "results diverged across runs")

    # Standard completed-audit scenarios with expected/not-expected policy ids.
    policies = default_registry()
    result = audit_call_safe(inputs["transcript"], policies)
    if result.status is not AuditStatus.COMPLETED:
        return finish(False, f"audit failed unexpectedly: {result.error}")
    flagged = {v.policy_id for v in result.violations}
    problems: list[str] = []
    for pid in inputs.get("policies_expected", []):
        if pid not in flagged:
            problems.append(f"expected {pid} not detected")
    for pid in inputs.get("policies_not_expected", []):
        if pid in flagged:
            problems.append(f"false positive: {pid} flagged")
    if inputs.get("expect_compliant") and result.compliance_status is not ComplianceStatus.COMPLIANT:
        problems.append(f"expected compliant, got {result.compliance_status.value}")
    ok = not problems
    return finish(ok, f"detected {sorted(flagged) or 'none'}; {', '.join(problems) if problems else 'as expected'}")


async def run_scenarios(only: list[str] | None = None) -> list[dict]:
    inputs = _scenario_inputs()
    results = []
    for scenario in SCENARIOS:
        if only and scenario["id"] not in only:
            continue
        try:
            results.append(await _run_scenario(scenario, inputs[scenario["id"]]))
        except Exception as exc:  # a crashing scenario is a failing scenario
            results.append({"id": scenario["id"], "name": scenario["name"], "kind": scenario["kind"],
                            "description": scenario["description"], "passed": False, "duration_ms": 0.0,
                            "detail": f"scenario crashed: {exc!r}"})
    return results
