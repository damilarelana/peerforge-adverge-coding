"""Service-layer tests (Parts 13, 341–357). No live server, no network."""
from __future__ import annotations

import json

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from gui.backend import main as service  # noqa: E402


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "ledger"))
    monkeypatch.setenv("ADVERGE_SOURCES_DIR", str(tmp_path / "sources"))
    service.IDEMPOTENCY.clear()
    with TestClient(service.app) as test_client:
        yield test_client


def test_health_and_info(client):
    health = client.get("/api/v3/health").json()
    assert health["status"] == "healthy"
    info = client.get("/api/v3/info").json()
    assert info["api_version"] == "v3"
    from adverge.modes.registry import PORTED_MODES

    assert len(info["modes"]) == len(PORTED_MODES) == 11
    assert "swarm_sequential" in info["modes"]
    assert "swarm_phased" in info["modes"]


def test_schema_lists_all_ported_modes(client):
    from adverge.modes.registry import PORTED_MODES

    schema = client.get("/api/v3/schema").json()
    modes = schema["properties"]["session_config"]["properties"]["mode"]["enum"]
    assert len(modes) == len(PORTED_MODES) == 11
    assert "swarm_sequential" in modes
    assert "swarm_phased" in modes


def test_schema_publishes_stage_modes_for_the_model_stages(client):
    schema = client.get("/api/v3/schema").json()
    stage = schema["properties"]["session_config"]["properties"]["stage_modes"]
    assert set(stage["properties"]) == {"critique", "revise"}
    assert stage["additionalProperties"] is False
    assert set(stage["properties"]["critique"]["enum"]) == set(service.MODE_INFO)
    assert set(stage["properties"]["revise"]["enum"]) == set(service.MODE_INFO)


def test_run_queues_the_stage_modes_it_received(client, monkeypatch):
    captured = {}

    class FakeQueue:
        def depth(self):
            return 0

        def enqueue(self, task_id, description, session_config):
            captured.update(session_config)

    monkeypatch.setattr(service, "_queue", lambda: FakeQueue())
    response = client.post(
        "/api/v3/run",
        json={"task_description": "x", "session_config": {
            "mode": "swarm_convergence",
            "stage_modes": {"critique": "swarm_solo", "revise": "swarm_sequential"}}},
        headers={"Authorization": "Bearer test-key"})
    assert response.status_code == 200, response.text
    assert captured["mode"] == "swarm_convergence"
    assert captured["stage_modes"] == {"critique": "swarm_solo",
                                       "revise": "swarm_sequential"}


def test_run_requires_api_key(client):
    response = client.post("/api/v3/run", json={"task_description": "x"})
    assert response.status_code == 401
    bad = client.post("/api/v3/run", json={"task_description": "x"},
                      headers={"Authorization": "Bearer wrong"})
    assert bad.status_code == 401


def test_run_rejects_empty_description(client):
    response = client.post("/api/v3/run", json={"task_description": "   "},
                           headers={"Authorization": "Bearer test-key"})
    assert response.status_code == 422


def test_modes_endpoint_serves_the_ac_selector_and_capabilities(client):
    from adverge.modes.registry import AC_MODES
    from adverge.orchestrator import MODES

    payload = client.get("/api/v3/modes").json()
    modes = payload["modes"]
    assert set(modes) == set(AC_MODES)
    assert set(payload["capabilities"][0]) >= {"id", "available", "integral"}
    assert {row["id"] for row in payload["capabilities"]} == {"batch", "rsi", "system"}
    # Nothing disappeared from dispatch: the capability ids still have a caller.
    assert set(modes) | {row["legacy_mode"] for row in payload["capabilities"]} == set(MODES)


def test_providers_never_leak_key_values(client, monkeypatch):
    monkeypatch.setenv("DEEPSEEK_API_KEY", "super-secret-value")
    payload = client.get("/api/v3/providers").json()
    text = json.dumps(payload)
    assert "super-secret-value" not in text
    states = {row["key_state"] for row in payload["providers"]}
    assert states <= {"present", "missing", "none"}


def test_unknown_task_is_404(client):
    assert client.get("/api/v3/status/nope").status_code == 404
    assert client.get("/api/v3/result/nope").status_code == 404


def test_index_serves_the_shell_without_the_key(client):
    """The page must not serialise the live key (environment-exposure triage)."""
    page = client.get("/").text
    assert "test-key" not in page
    assert "bootOptions" not in page
    assert "apiKey" not in page


def test_budget_roundtrip(client):
    response = client.post("/api/v3/cost/budget", json={"usd": 2.5},
                           headers={"Authorization": "Bearer test-key"})
    assert response.json()["usd"] == 2.5
    assert client.get("/api/v3/cost/budget").json()["usd"] == 2.5
    cleared = client.post("/api/v3/cost/budget", json={"usd": None},
                          headers={"Authorization": "Bearer test-key"})
    assert cleared.json()["usd"] is None


def test_review_bulk_validates_action(client):
    headers = {"Authorization": "Bearer test-key"}
    assert client.post("/api/v3/review/bulk", json={"action": "nope", "ids": ["a"]},
                       headers=headers).status_code == 422
    ok = client.post("/api/v3/review/bulk",
                     json={"action": "approve", "ids": ["a", "b"]}, headers=headers)
    assert ok.json()["count"] == 2
    assert ok.json()["receipt"]

def test_observability_projection_is_authenticated_and_shaped(client):
    headers = {"Authorization": "Bearer test-key"}
    assert client.get("/api/v3/observability").status_code == 401
    payload = client.get(
        "/api/v3/observability?limit=10&window_minutes=60&bucket_minutes=5",
        headers=headers).json()
    assert payload["observed"] is True
    assert payload["window_minutes"] == 60
    assert payload["bucket_minutes"] == 5
    assert len(payload["buckets"]) == 12
    for key in ("runs", "running", "failed", "interrupted", "events",
                "artefacts", "artefact_bytes", "phases"):
        assert key in payload["totals"]
    for stage in payload["flow"]:
        assert {"key", "label", "total", "completed", "tone"} <= set(stage)
    for job in payload["jobs"]:
        assert "#/work/" in job["href"]
        assert job["phases"] >= job["completed"]
    for event in payload["events"]:
        assert event["severity"] in ("ok", "warn", "fail", "info")
        assert event["href"].startswith(("#/work/", "#/review/", "#/sources/"))
    for check in payload["checks"]:
        assert check["mark"].startswith("[")


def test_observability_includes_persisted_operator_events(client, tmp_path, monkeypatch):
    monkeypatch.setattr(service, "_state_dir", lambda: tmp_path)
    (tmp_path / "review_decisions.jsonl").write_text(
        '{"ts": %f, "item_id": "r1", "action": "reject", "reason": "no tests"}\n'
        % __import__("time").time(), encoding="utf-8")
    (tmp_path / "pattern_promotions.jsonl").write_text(
        '{"ts": %f, "pattern_id": "p1", "source_id": "src-1"}\n'
        % __import__("time").time(), encoding="utf-8")
    payload = client.get(
        "/api/v3/observability?limit=20&window_minutes=60",
        headers={"Authorization": "Bearer test-key"}).json()
    kinds = {row["kind"] for row in payload["events"]}
    assert "review_reject" in kinds
    assert "pattern_promoted" in kinds
    links = {row["kind"]: row["href"] for row in payload["events"]}
    assert links["review_reject"] == "#/review/queue"
    assert links["pattern_promoted"] == "#/sources/patterns"


def test_conversations_endpoint_is_read_only_and_sqlite_backed(client, tmp_path, monkeypatch):
    import sqlite3
    path = tmp_path / "agents.db"
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE conversations (id TEXT PRIMARY KEY, title TEXT, agent TEXT, updated_at TEXT, messages INTEGER)")
    db.execute("INSERT INTO conversations VALUES ('c1','QA one','opencode','2026-11-07T19:00:00Z',4)")
    db.commit()
    db.close()
    monkeypatch.setenv("ADVERGE_AGENTSVIEW_DB", str(path))
    assert client.get("/api/v3/conversations").status_code == 401
    payload = client.get("/api/v3/conversations",
                         headers={"Authorization": "Bearer test-key"}).json()
    assert payload["observed"] is True
    assert payload["items"][0]["id"] == "c1"
    assert payload["items"][0]["messages"] == 4


def test_conversations_reports_missing_store_without_fabricating(client, tmp_path, monkeypatch):
    monkeypatch.setenv("ADVERGE_AGENTSVIEW_DB", str(tmp_path / "missing.db"))
    payload = client.get("/api/v3/conversations",
                         headers={"Authorization": "Bearer test-key"}).json()
    assert payload["observed"] is False
    assert payload["items"] == []
    assert "not found" in payload["reason"]


def test_review_bulk_persists_one_decision_per_item(client, tmp_path, monkeypatch):
    monkeypatch.setattr(service, "_state_dir", lambda: tmp_path)
    response = client.post("/api/v3/review/bulk",
                           json={"action": "approve", "ids": ["a", "b"]},
                           headers={"Authorization": "Bearer test-key"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["recorded"] == 2
    rows = [json.loads(line) for line in
            (tmp_path / "review_decisions.jsonl").read_text().splitlines()]
    assert {row["item_id"] for row in rows} == {"a", "b"}
    assert all(row["bulk"] is True and row["receipt"] == payload["receipt"]
               for row in rows)


def test_run_rejects_oversized_description(client):
    response = client.post("/api/v3/run",
                           json={"task_description": "x" * 20001},
                           headers={"Authorization": "Bearer test-key"})
    assert response.status_code == 422
    assert "20,000" in response.text


def test_source_text_bounds_are_enforced(client):
    headers = {"Authorization": "Bearer test-key"}
    assert client.post("/api/v3/sources/text",
                       json={"title": "x" * 201, "body": "hi"},
                       headers=headers).status_code == 422
    assert client.post("/api/v3/sources/text",
                       json={"title": "ok", "body": "x" * 200001},
                       headers=headers).status_code == 422


def test_upload_filename_is_basename_only(client):
    response = client.post("/api/v3/sources/files",
                           files={"files": ("../../evil.txt", b"body", "text/plain")},
                           headers={"Authorization": "Bearer test-key"})
    assert response.status_code == 200
    source = response.json()["sources"][0]
    assert source["title"] == "evil.txt"
    assert ".." not in source["url"]
