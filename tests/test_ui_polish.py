"""Contract tests for the observability and polish pass (Parts 349/350/351).

Every assertion here is about a value a surface or the CLI actually reads. A
route that exists but returns an unusable shape is still a broken control, so
the shape is asserted, not just the status code.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from gui.backend import main as service  # noqa: E402

KEY = {"Authorization": "Bearer test-key"}


@pytest.fixture()
def client(monkeypatch, tmp_path):
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "ledger"))
    monkeypatch.setenv("ADVERGE_SOURCES_DIR", str(tmp_path / "sources"))
    monkeypatch.setattr(service, "TASKS_DIR", tasks)
    service.IDEMPOTENCY.clear()
    with TestClient(service.app) as test_client:
        yield test_client


def _task(tasks: Path, ident: str = "t1") -> Path:
    root = tasks / ident
    (root / "verification").mkdir(parents=True)
    (root / "work" / "s0" / "r1" / "opencode").mkdir(parents=True)
    (root / "final").mkdir()
    (root / "session_config.json").write_text(
        json.dumps({"mode": "swarm_solo", "source_ids": []}), encoding="utf-8")
    (root / "cost.json").write_text(json.dumps({
        "cost_usd": 0.5, "input_tokens": 10, "output_tokens": 20,
        "updated_at": "2026-11-05T10:00:00Z"}), encoding="utf-8")
    (root / "execugraph.json").write_text(json.dumps({
        "nodes": {"START": {"status": "completed", "kind": "meta"},
                  "INGESTION": {"status": "completed", "kind": "phase"}},
        "edges": [["START", "INGESTION"]],
        "metrics": {"total_nodes": 2}}), encoding="utf-8")
    (root / "verification" / "muse_s0_r1.json").write_text(json.dumps({
        "agent_id": "opencode", "pytest": 0, "mypy_exit": 0,
        "coverage_line": 0.8}), encoding="utf-8")
    (root / "final" / "stage_output.md").write_text("# done\n", encoding="utf-8")
    (root / "membership.json").write_text(json.dumps({
        "members": [{"agent_id": "opencode", "harness": "opencode", "state": "active"}]}),
        encoding="utf-8")
    return root


def test_storage_shape_is_measured(client):
    payload = client.get("/api/v3/system/storage").json()
    assert payload["observed"] is True
    for key in ("tasks", "sources", "ledger"):
        assert set(payload[key]) >= {"bytes", "files"}
        assert isinstance(payload[key]["bytes"], int)
    assert isinstance(payload["total_bytes"], int)
    assert payload["total_bytes"] >= 0


def test_agents_carry_a_schedulable_fact(client, monkeypatch):
    monkeypatch.setenv("ADVERGE_AGENT_MODE", "offline")
    payload = client.get("/api/v3/agents").json()
    assert payload["total"] >= 1
    row = payload["agents"][0]
    assert row["schedulable"] is True
    assert row["status"] == "routable"
    assert row["key_state"] in ("present", "missing", "none")


def test_harness_status_has_both_the_boolean_and_the_tri_state(client, monkeypatch):
    monkeypatch.setenv("ADVERGE_AGENT_MODE", "http")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    payload = client.get("/api/v3/settings/harness-status").json()
    assert payload["agent_mode"] == "http" and payload["key_required"] is True
    row = next(iter(payload["statuses"].values()))
    assert isinstance(row["key_present"], bool)
    assert isinstance(row["schedulable"], bool)
    assert row["key_state"] in ("present", "missing", "none")
    assert row["sched"] in ("routable", "blocked")


def test_cost_summary_aliases_and_mode_rows(client, monkeypatch, tmp_path):
    monkeypatch.setattr(service, "TASKS_DIR", tmp_path / "tasks")
    _task(tmp_path / "tasks")
    payload = client.get("/api/v3/cost/summary", params={"window": "all"}).json()
    assert payload["total_usd"] == payload["spend_usd"] == payload["usd"]
    assert payload["tokens"]["total"] == 30
    assert payload["total_tokens"] == 30
    assert isinstance(payload["modes"], list) and payload["modes"]
    assert payload["modes"][0]["mode"] == "swarm_solo"


def test_quality_trend_has_rate_and_date(client, monkeypatch, tmp_path):
    monkeypatch.setattr(service, "TASKS_DIR", tmp_path / "tasks")
    _task(tmp_path / "tasks")
    payload = client.get("/api/v3/quality/trend", params={"days": 30}).json()
    assert payload["series"], payload
    point = payload["series"][0]
    assert point["rate"] == point["pass_rate"] == 1.0
    assert point["date"]
    assert payload["summary"]["checks"] == 1


def test_run_artefacts_are_one_read_for_the_tabs(client, monkeypatch, tmp_path):
    monkeypatch.setattr(service, "TASKS_DIR", tmp_path / "tasks")
    _task(tmp_path / "tasks")
    payload = client.get("/api/v3/run/t1/artefacts").json()
    assert payload["observed"] is True
    assert payload["verification"]["summary"]["passed"] == 1
    assert payload["workflow"]["nodes"]
    assert payload["subagents"][0]["agent_id"] == "opencode"
    assert any(row["name"] == "stage_output.md"
               for row in payload["files"]["generated"])


def test_status_carries_tokens_total_and_inputs(client, monkeypatch, tmp_path):
    monkeypatch.setattr(service, "TASKS_DIR", tmp_path / "tasks")
    _task(tmp_path / "tasks")
    payload = client.get("/api/v3/status/t1").json()
    assert payload["mode"] == "swarm_solo"
    assert payload["tokens"]["total"] == 30
    assert payload["verification"]["passed"] == 1
    assert payload["inputs"] == []


def test_phase_timeline_is_dependency_ordered(client, monkeypatch, tmp_path):
    tasks = tmp_path / "tasks"
    monkeypatch.setattr(service, "TASKS_DIR", tasks)
    root = _task(tasks)
    (root / "execugraph.json").write_text(json.dumps({
        "nodes": {
            "FINAL_OUTPUT": {"status": "completed", "dependencies": ["S0"]},
            "S0": {"status": "completed", "dependencies": ["START"]},
            "START": {"status": "completed", "dependencies": []},
        },
        "edges": [["START", "S0"], ["S0", "FINAL_OUTPUT"]],
        "metrics": {}}), encoding="utf-8")
    payload = client.get("/api/v3/status/t1").json()
    assert [row["node"] for row in payload["progress"]] == [
        "START", "S0", "FINAL_OUTPUT"]


def test_image_upload_is_not_decoded_as_prompt_text(client):
    response = client.post("/api/v3/sources/files",
                           files={"files": ("pixel.png", b"\x89PNG\r\n\x1a\n\x00\x00")},
                           headers=KEY)
    assert response.status_code == 200, response.text
    row = response.json()["sources"][0]
    assert row["kind"] == "image"
    assert row["extract"]["chars"] == 0


def test_ready_alias_selects_curated_rows(client):
    created = client.post("/api/v3/sources/text",
                          json={"title": "Ready ref", "body": "hello"}, headers=KEY)
    source_id = created.json()["source"]["id"]
    ready = client.get("/api/v3/sources", params={"status": "ready"}).json()
    assert source_id in {row["id"] for row in ready["items"]}


def test_source_roundtrip_and_filters(client):
    created = client.post("/api/v3/sources/text",
                          json={"title": "Alpha", "body": "def alpha():\n    return 1\n"},
                          headers=KEY).json()
    assert created["id"] and created["status"] == "ready"
    source_id = created["id"]
    one = client.get("/api/v3/sources/" + source_id).json()
    assert one["title"] == "Alpha" and one["extract"]["chars"] > 0
    filtered = client.get("/api/v3/sources", params={"q": "alph"}).json()
    assert [row["id"] for row in filtered["items"]] == [source_id]
    updated = client.post("/api/v3/sources/" + source_id,
                          json={"title": "Beta", "tags": ["x", "y"]},
                          headers=KEY).json()
    assert updated["source"]["title"] == "Beta"
    assert updated["source"]["tags"] == ["x", "y"]
    deleted = client.delete("/api/v3/sources/" + source_id, headers=KEY)
    assert deleted.status_code == 200 and deleted.json()["status"] == "tombstone"
    assert client.get("/api/v3/sources/" + source_id).status_code == 404
    assert client.get("/api/v3/sources", params={"q": "beta"}).json()["items"] == []


def test_sources_discovered_still_routes_before_the_id_route(client):
    payload = client.get("/api/v3/sources/discovered").json()
    assert payload["observed"] is True and "items" in payload


def test_provider_overlay_is_visible_to_routing(client):
    created = client.post("/api/v3/settings/providers", json={
        "id": "local", "provider": "local", "display_name": "Local",
        "base_url": "https://example.org/v1", "api_protocol": "openai-chat",
        "models": [{"id": "tiny", "name": "Tiny"}],
    }, headers=KEY)
    assert created.status_code == 200, created.text
    ident = created.json()["provider"]["id"]
    providers = client.get("/api/v3/settings/providers").json()["providers"]
    assert ident in {row["id"] for row in providers}
    harness = sorted(client.get("/api/v3/settings/harness-status").json()["statuses"])[0]
    mapped = client.put("/api/v3/settings/mappings/" + harness,
                        json={"provider_id": ident, "model_id": "tiny"},
                        headers=KEY)
    assert mapped.status_code == 200
    status = client.get("/api/v3/settings/harness-status").json()["statuses"][harness]
    assert status["model_applied"] is True
    assert status["route_model"] == "tiny"
    assert status["base_url"] == "https://example.org/v1"
    assert status["schedulable"] is True  # offline mode needs no key


def test_review_accepts_the_decision_alias(client, tmp_path):
    tasks = tmp_path / "tasks"
    task = tasks / "t1"
    task.mkdir(parents=True)
    (task / "review_queue.json").write_text(json.dumps([{
        "id": "r1", "task_id": "t1", "reason": "gate blocked", "status": "pending",
        "version": 1}]), encoding="utf-8")
    ok = client.post("/api/v3/review/r1/decision",
                     json={"decision": "reject", "reason": "no tests"},
                     headers=KEY)
    assert ok.status_code == 200 and ok.json()["action"] == "reject"


def test_bulk_reject_requires_a_reason(client):
    missing = client.post("/api/v3/review/bulk",
                          json={"action": "reject", "ids": ["a"]}, headers=KEY)
    assert missing.status_code == 422
    ok = client.post("/api/v3/review/bulk",
                     json={"action": "reject", "ids": ["a"], "note": "wrong"},
                     headers=KEY)
    assert ok.status_code == 200 and ok.json()["receipt"]
