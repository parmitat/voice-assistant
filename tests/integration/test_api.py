"""Integration tests against the live API (uvicorn on BACKEND_URL)."""

import uuid

from tests.conftest import api_url  # noqa: F401  (fixture module)


def _call(call_id, text="I am an AI voice assistant. Your loan approval is guaranteed tomorrow."):
    return {"transcript": {"call_id": call_id, "product": "loan",
                           "turns": [{"speaker": "agent", "text": text}, {"speaker": "customer", "text": "ok"}]}}


def test_submit_is_idempotent_and_detail_is_masked(client):
    call_id = f"TEST_API-{uuid.uuid4().hex[:8]}"
    first = client.post("/calls", json=_call(call_id, "I am an AI voice assistant. Your loan approval is guaranteed. Email: ravi.k@example.com"))
    assert first.status_code == 200 and first.json()["duplicate"] is False
    second = client.post("/calls", json=_call(call_id, "something else entirely"))
    assert second.status_code == 200 and second.json()["duplicate"] is True
    assert second.json()["audit"]["id"] == first.json()["audit"]["id"]

    detail = client.get(f"/calls/{call_id}").json()
    assert "ravi.k@example.com" not in str(detail)
    assert {v["policy_id"] for v in detail["audit"]["violations"]} >= {"POL-FIN-001", "POL-PII-001"}


def test_invalid_transcript_is_structured_422(client):
    res = client.post("/calls", json={"transcript": {"call_id": "TEST_BAD", "turns": []}})
    assert res.status_code == 422
    assert res.json()["detail"]["code"] == "validation_failed"
    assert client.get("/calls/TEST_BAD").status_code == 404


def test_invalid_policy_rule_rejected(client):
    res = client.post("/policies", json={"policy_id": "TEST_POL_BAD", "name": "bad", "category": "custom",
                                         "rule": {"kind": "regex_match", "patterns": ["[oops"]}})
    assert res.status_code == 400 and res.json()["detail"]["code"] == "invalid_policy"


def test_mutation_presets_execute_engine(client):
    expected = {"MUT-001": ("added", "POL-FIN-001"), "MUT-002": ("added", "POL-DISC-001"),
                "MUT-003": ("added", "POL-PII-001"), "MUT-004": ("added", "POL-ESC-001"),
                "MUT-005": ("resolved", "POL-FIN-001")}
    for scenario_id, (bucket, policy_id) in expected.items():
        res = client.post("/mutation/run", json={"scenario_id": scenario_id})
        assert res.status_code == 200, res.text
        assert policy_id in {v["policy_id"] for v in res.json()[bucket]}, scenario_id


def test_benchmark_endpoint_reports_measured_values(client):
    res = client.post("/benchmark/run", json={"n": 200, "modes": ["sequential"], "batch_sizes": [50]})
    assert res.status_code == 200
    body = res.json()
    config = body["configurations"][0]
    assert config["completed"] == 200 and config["failed"] == 0 and config["throughput_cps"] > 0
    assert body["detection"]["precision"] is not None
    assert client.post("/benchmark/run", json={"n": 100000}).status_code in (400, 422)


def test_overview_shape(client):
    body = client.get("/stats/overview").json()
    assert body["total_audits"] >= 0 and 0 <= body["compliance_rate"] <= 100
