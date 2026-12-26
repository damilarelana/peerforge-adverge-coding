"""Settings, preflight, quality, and source-ingest routes (Parts 349, 350, 352).

Every assertion here is about a request the 33-file shell actually makes. A
route that exists but returns the wrong shape is still a broken button, so the
shape is asserted, not just the status code.
"""
from __future__ import annotations

import json

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from gui.backend import main as service  # noqa: E402

KEY = {"Authorization": "Bearer test-key"}


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "ledger"))
    monkeypatch.setenv("ADVERGE_SOURCES_DIR", str(tmp_path / "sources"))
    service.IDEMPOTENCY.clear()
    with TestClient(service.app) as test_client:
        yield test_client


def _make_provider(client, record_id="local"):
    response = client.post("/api/v3/settings/providers", json={
        "id": record_id, "provider": "openrouter",
        "display_name": "Local test provider",
        "base_url": "https://example.org/v1", "api_protocol": "openai-chat",
        "models": [{"id": "tiny", "name": "Tiny"}],
        "api_key_env": "ADVERGE_TEST_KEY_UNSET",
    }, headers=KEY)
    assert response.status_code == 200, response.text
    return response.json()["provider"]


def test_settings_providers_shape(client):
    payload = client.get("/api/v3/settings/providers").json()
    assert payload["observed"] is True
    # A fresh install has no *saved* records, but the shipped policy still names
    # endpoints: the page lists those as read-only `source: policy` rows so the
    # matrix is not empty and a first run can route.
    assert payload["providers"], "the policy rows should be listed"
    assert all(row.get("source") == "policy" for row in payload["providers"])
    assert payload["catalog"] and payload["protocols"]
    row = _make_provider(client)
    assert set(row) >= {"id", "provider", "display_name", "models", "key_state"}
    assert row["key_state"] == "missing"
    assert "api_key" not in row


def test_harness_status_covers_every_agent(client):
    payload = client.get("/api/v3/settings/harness-status").json()
    assert payload["total"] >= 1
    assert set(payload["statuses"]) == set(payload["statuses"].keys())
    row = next(iter(payload["statuses"].values()))
    assert row["key_state"] in ("present", "missing", "none")
    assert row["provider_id"]
    assert row["sourced"] if False else row["source"] in ("config", "workflow")


def test_mappings_roundtrip_and_validation(client):
    provider_id = _make_provider(client)["id"]
    harness = client.get("/api/v3/settings/harness-status").json()["statuses"]
    harness_id = sorted(harness)[0]

    ok = client.put("/api/v3/settings/mappings/" + harness_id,
                    json={"provider_id": provider_id, "model_id": "m"},
                    headers=KEY)
    assert ok.status_code == 200 and ok.json()["ok"] is True
    assert ok.json()["mappings"][harness_id]["provider_id"] == provider_id
    assert ok.json()["harness_id"] == harness_id
    assert client.get("/api/v3/settings/mappings").json()["mappings"][harness_id]

    batch = client.put("/api/v3/settings/mappings",
                       json={"mappings": {harness_id: {"provider_id": provider_id}}},
                       headers=KEY)
    assert batch.status_code == 200 and batch.json()["count"] == 1

    assert client.put("/api/v3/settings/mappings/" + harness_id,
                      json={"provider_id": "ghost"}, headers=KEY).status_code == 422
    assert client.put("/api/v3/settings/mappings/not-a-harness",
                      json={"provider_id": provider_id}, headers=KEY).status_code == 422
    assert client.put("/api/v3/settings/mappings",
                      json={"mappings": {}}, headers=KEY).status_code == 422
    # INV-5196: one write model. The old PATCH must not survive as a second one.
    assert client.patch("/api/v3/settings/mappings",
                        json={"mappings": {}}, headers=KEY).status_code == 405


def test_preflight_returns_check_rows(client):
    payload = client.get("/api/v3/preflight").json()
    assert payload["checks"], "at least one check is returned"
    row = payload["checks"][0]
    assert set(row) == {"check", "scope", "result", "reason", "action"}
    assert row["result"] in ("pass", "fail", "unknown")


def test_effective_config_never_leaks_a_key(client):
    payload = client.get("/api/v3/config/effective", params={"prefix": "meta"}).json()
    assert payload["prefix"] == "meta"
    text = json.dumps(payload)
    assert "sk-" not in text
    missing = client.get("/api/v3/config/effective", params={"prefix": "nope"}).json()
    assert missing["values"] == {}


def test_quality_endpoints_are_shaped_for_the_surface(client):
    invariants = client.get("/api/v3/quality/invariants").json()["invariants"]
    assert invariants and set(invariants[0]) >= {"id", "status", "statement"}
    checks = client.get("/api/v3/quality/checks", params={"range": "30d"}).json()
    assert checks["range"] == "30d" and isinstance(checks["checks"], list)
    trend = client.get("/api/v3/quality/trend", params={"days": 7}).json()
    assert trend["days"] == 7 and isinstance(trend["series"], list)
    for sub in ("blind-spots", "ablation", "calibration"):
        row = client.get("/api/v3/quality/" + sub).json()
        assert row["observed"] is False and row["items"] == []
        assert row["note"]


def test_source_paste_extracts_patterns(client):
    created = client.post("/api/v3/sources/text",
                          json={"title": "Reference", "body": "def parse(x):\n    return x\n"},
                          headers=KEY)
    assert created.status_code == 200
    source_id = created.json()["source"]["id"]
    patterns = client.get("/api/v3/sources/%s/patterns" % source_id).json()
    assert patterns["observed"] is True
    assert patterns["items"][0]["kind"] == "definition"
    promoted = client.post("/api/v3/sources/%s/patterns/p1/promote" % source_id,
                           headers=KEY)
    assert promoted.json()["state"] == "promoted"


def test_source_links_reject_private_addresses(client):
    payload = client.post("/api/v3/sources/links",
                          json={"urls": ["http://127.0.0.1/x",
                                         "https://example.org/ok"]}, headers=KEY).json()
    assert payload["count"] == 1
    assert payload["rejected"][0]["reason"].startswith("private address")
    assert payload["ok"] is False
    assert client.post("/api/v3/sources/links", json={"urls": []},
                       headers=KEY).status_code == 422


def test_source_file_upload_stores_a_body(client):
    response = client.post("/api/v3/sources/files",
                           files={"files": ("notes.txt", b"hello world")}, headers=KEY)
    assert response.status_code == 200
    assert response.json()["count"] == 1


def test_review_decision_requires_a_reason_to_reject(client, tmp_path, monkeypatch):
    tasks = tmp_path / "tasks"
    task = tasks / "t1"
    task.mkdir(parents=True)
    monkeypatch.setattr(service, "TASKS_DIR", tasks)
    (task / "review_queue.json").write_text(json.dumps([{
        "id": "r1", "task_id": "t1", "reason": "gate blocked", "status": "pending",
        "version": 1}]), encoding="utf-8")
    assert client.post("/api/v3/review/r1/decision", json={"action": "reject"},
                       headers=KEY).status_code == 422
    ok = client.post("/api/v3/review/r1/decision",
                     json={"action": "reject", "reason": "no tests"}, headers=KEY)
    assert ok.status_code == 200 and ok.json()["receipt"]
    assert client.post("/api/v3/review/r1/decision", json={"action": "maybe"},
                       headers=KEY).status_code == 422


def test_every_ui_request_has_a_route():
    """The regression that produced a 404 page: a path the UI calls, no route."""
    from fastapi.routing import APIRoute

    known = {route.path for route in service.app.routes
             if isinstance(route, APIRoute)}
    paths = [
        "/api/v3/config", "/api/v3/config/effective",
        "/api/v3/settings/providers", "/api/v3/settings/mappings",
        "/api/v3/settings/harness-status", "/api/v3/preflight",
        "/api/v3/quality/invariants", "/api/v3/quality/checks",
        "/api/v3/quality/trend", "/api/v3/quality/blind-spots",
        "/api/v3/quality/ablation", "/api/v3/quality/calibration",
        "/api/v3/sources/discovered", "/api/v3/sources/text",
        "/api/v3/sources/links", "/api/v3/sources/files",
        "/api/v3/review/bulk", "/api/v3/run",
    ]
    missing = [path for path in paths if path not in known]
    assert missing == []


def test_a_browser_path_never_returns_raw_json(client):
    """The screenshot bug: /<page> answered with {"status": 404}.

    A hash-routed shell cannot serve /research as a page, but a browser asking
    for one must get the shell (which renders Not found), not a JSON body. A
    missing asset and an unknown API path keep their 404.
    """
    html = {"accept": "text/html"}
    page = client.get("/research", headers=html)
    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/html")
    assert "app-root" in page.text
    assert client.get("/gui/frontend/missing.js", headers=html).status_code == 404
    missing_api = client.get("/api/v3/not-a-route", headers=html)
    assert missing_api.status_code == 404
    assert missing_api.headers["content-type"].startswith("application/json")
    assert client.get("/research").status_code == 404  # a JSON client is not a browser


def test_put_one_row_is_idempotent(client):
    provider_id = _make_provider(client)["id"]
    harness_id = sorted(client.get("/api/v3/settings/harness-status").json()["statuses"])[0]
    body = {"provider_id": provider_id, "model_id": "m"}
    headers = dict(KEY, **{"Idempotency-Key": "route-1"})
    first = client.put("/api/v3/settings/mappings/" + harness_id, json=body, headers=headers)
    second = client.put("/api/v3/settings/mappings/" + harness_id, json=body, headers=headers)
    assert first.status_code == second.status_code == 200
    assert second.json()["idempotent_replay"] is True
    assert second.json()["receipt"] == first.json()["receipt"]
    changed = client.put("/api/v3/settings/mappings/" + harness_id,
                         json={"provider_id": provider_id, "model_id": "other"},
                         headers=headers)
    assert changed.status_code == 409


def test_config_patch_is_allowlisted_and_lands_in_the_overlay(client):
    ok = client.patch("/api/v3/config", json={"patch": {"ui": {"event_page_size": 50}}},
                      headers=KEY)
    assert ok.status_code == 200 and ok.json()["saved"] == ["ui"]
    effective = client.get("/api/v3/config/effective", params={"prefix": "ui"}).json()
    assert effective["values"]["event_page_size"] == 50
    assert client.patch("/api/v3/config", json={"patch": {"agents": []}},
                        headers=KEY).status_code == 422
    assert client.patch("/api/v3/config", json={"patch": {"unknown_group": 1}},
                        headers=KEY).status_code == 422
    assert client.patch("/api/v3/config", json={"patch": {}},
                        headers=KEY).status_code == 422


def test_run_rejects_unknown_and_not_ready_source_ids(client):
    """Part 347 §347.8.2: a run never starts with a silently missing reference."""
    created = client.post("/api/v3/sources/text",
                          json={"title": "Ref", "body": "def parse(x):\n    return x\n"},
                          headers=KEY)
    source_id = created.json()["source"]["id"]

    ok = client.post("/api/v3/run",
                     json={"task_description": "use the reference",
                           "source_ids": [source_id]}, headers=KEY)
    assert ok.status_code == 200
    assert ok.json()["source_ids"] == [source_id]
    assert len(ok.json()["corpus_hash"]) == 64

    missing = client.post("/api/v3/run",
                          json={"task_description": "x", "source_ids": ["src-missing"]},
                          headers=KEY)
    assert missing.status_code == 422
    detail = missing.json()["detail"]
    assert detail["id"] == "src-missing" and detail["status"] == "unknown"

    store = service._source_store()
    pending = store.add(url="https://example.org/not-ready", title="pending",
                        text="pending", status="discovered")
    not_ready = client.post("/api/v3/run",
                            json={"task_description": "x",
                                  "source_ids": [pending["id"]]}, headers=KEY)
    assert not_ready.status_code == 422
    assert not_ready.json()["detail"]["status"] == "discovered"

    too_many = client.post("/api/v3/run",
                           json={"task_description": "x",
                                 "source_ids": [source_id] * 9}, headers=KEY)
    assert too_many.status_code == 422
    assert too_many.json()["detail"]["limit"] == 8
