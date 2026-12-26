"""Program discovery endpoints: four calls, four rules.

A read never starts a search, the browser sends an application *name* (never a
path), no payload carries the broker token, and a missing broker/runtime is a
named refusal with an operator path.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from adverge import autosim_service as service_mod  # noqa: E402
from gui.backend import main as service  # noqa: E402

KEY = {"Authorization": "Bearer test-key"}


@pytest.fixture()
def fake_autosim(tmp_path):
    path = tmp_path / "autosim"
    path.write_text("""#!/bin/sh
case "$1" in
  --version) echo "9.9.9"; exit 0 ;;
  viz) echo "AutoSim viewer: http://127.0.0.1:8781/"; sleep 30; exit 0 ;;
  run)
    prev=""
    kb=""
    for a in "$@"; do
      [ "$prev" = "--kb" ] && kb="$a"
      prev="$a"
    done
    [ -n "$kb" ] && : > "$kb"
    [ -n "$kb" ] && printf '%s\\n' "# Summary" "" "Admitted a damped-wave program." > "$(dirname "$kb")/summary.md"
    echo "fake run: $*"
    exit 0 ;;
esac
exit 0
""", encoding="utf-8")
    path.chmod(0o755)
    return path


@pytest.fixture()
def broker(fake_autosim, tmp_path):
    instance = service_mod.Broker(str(fake_autosim), state_dir=tmp_path / "broker-state")
    server = service_mod.make_server(instance, 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield instance
    instance.stop_viewer()
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


@pytest.fixture()
def pointed(monkeypatch, broker, tmp_path):
    monkeypatch.setenv("PEERFORGE_AUTOSIM_URL", "http://127.0.0.1:%d" % broker.port)
    monkeypatch.setenv("PEERFORGE_AUTOSIM_TOKEN", broker.token)
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    state = tmp_path / "state"
    monkeypatch.setattr(service, "STATE_ROOT", state)
    monkeypatch.setattr(service, "TASKS_DIR", state / "tasks")
    provider_state = tmp_path / "provider-state"
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(provider_state))
    from adverge.routing import provider_store
    provider_store.save_record({
        "id": "autosim-test", "provider": "example",
        "display_name": "AutoSim Test", "base_url": "https://offline.test/v1",
        "api_protocol": "openai-chat", "api_key_env": "AUTOSIM_TEST_KEY",
        "key_required": False, "models": [{"id": "model-pi"}],
        "model": "model-pi",
    })
    provider_store.save_mappings({
        "pi": {"provider_id": "autosim-test", "model_id": "model-pi",
               "enabled": True},
    })
    return broker


@pytest.fixture()
def client(pointed):
    return TestClient(service.app)


def _make_app(tmp_path, name="toy"):
    repo = tmp_path / "state" / "autosim" / "apps" / name
    (repo / "autosim").mkdir(parents=True)
    return repo / "autosim"


def test_status_without_a_broker_is_a_named_gap(pointed, monkeypatch, client):
    for name in ("PEERFORGE_AUTOSIM_TOKEN", "PEERFORGE_AUTOSIM_TOKEN_FILE",
                 "PEERFORGE_AUTOSIM_URL"):
        monkeypatch.delenv(name, raising=False)
    response = client.get("/api/v3/autosim/status")
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["reason"]
    assert body["operator_path"] == service.autosim_client.DOC
    assert body["limits"] == {"iterations": [1, service.autosim_client.MAX_ITERATIONS]}


def test_status_reads_the_shared_broker_and_lists_apps(pointed, client, tmp_path):
    app = _make_app(tmp_path)
    response = client.get("/api/v3/autosim/status")
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True and body["ready"] is True
    assert body["autosim"] == "9.9.9"
    assert body["apps"] == [{"name": "toy", "path": str(app)}]
    assert pointed.token not in json.dumps(body)


def test_a_read_never_starts_a_run(pointed, client):
    before = dict(pointed._runs)
    assert client.get("/api/v3/autosim/status").status_code == 200
    assert dict(pointed._runs) == before


def test_discover_requires_the_api_key(pointed, client, tmp_path):
    _make_app(tmp_path)
    response = client.post("/api/v3/autosim/discover",
                           json={"app": "toy", "dataset": "toy", "iterations": 1})
    assert response.status_code == 401


def test_discover_without_a_broker_is_503(pointed, client, monkeypatch, tmp_path):
    for name in ("PEERFORGE_AUTOSIM_TOKEN", "PEERFORGE_AUTOSIM_TOKEN_FILE"):
        monkeypatch.delenv(name, raising=False)
    response = client.post("/api/v3/autosim/discover", headers=KEY,
                           json={"app": "toy", "dataset": "toy"})
    assert response.status_code == 503
    assert response.json()["detail"]["error"] == "autosim_unavailable"


@pytest.mark.parametrize("name", ["../escape", "/etc", "a/b", ""])
def test_discover_refuses_a_path_instead_of_a_name(pointed, client, tmp_path, name):
    _make_app(tmp_path)
    response = client.post("/api/v3/autosim/discover", headers=KEY,
                           json={"app": name, "dataset": "toy"})
    assert response.status_code == 400
    assert response.json()["detail"]["error"] == "app_unknown"


def test_discover_requires_a_dataset(pointed, client, tmp_path):
    _make_app(tmp_path)
    response = client.post("/api/v3/autosim/discover", headers=KEY,
                           json={"app": "toy", "dataset": "  "})
    assert response.status_code == 400
    assert response.json()["detail"]["error"] == "dataset_required"


@pytest.mark.parametrize("value", [0, 21, -3, "two"])
def test_discover_refuses_a_bad_iteration_count(pointed, client, tmp_path, value):
    _make_app(tmp_path)
    response = client.post("/api/v3/autosim/discover", headers=KEY,
                           json={"app": "toy", "dataset": "toy", "iterations": value})
    assert response.status_code == 400
    assert response.json()["detail"]["error"] == "bad_iterations"


def test_discover_starts_one_run_with_the_resolved_directory(pointed, client, tmp_path):
    app = _make_app(tmp_path)
    response = client.post("/api/v3/autosim/discover", headers=KEY,
                           json={"app": "toy", "dataset": "toy", "iterations": 2})
    assert response.status_code == 200
    body = response.json()
    assert body["app"] == "toy" and body["app_dir"] == str(app)
    row = pointed._runs[body["run_id"]]
    assert row["app"] == str(app) and row["dataset"] == "toy"
    assert pointed.token not in json.dumps(body)


def test_viewer_starts_and_stops(pointed, client, tmp_path):
    _make_app(tmp_path)
    started = client.post("/api/v3/autosim/discover", headers=KEY,
                          json={"app": "toy", "dataset": "toy"}).json()
    run_id = started["run_id"]
    deadline = time.monotonic() + 5
    while pointed._runs[run_id]["status"] == "running" and time.monotonic() < deadline:
        time.sleep(0.05)
    response = client.post("/api/v3/autosim/viewer", headers=KEY,
                           json={"run_id": run_id})
    assert response.status_code == 200
    assert response.json()["url"] == "http://127.0.0.1:8781/"
    response = client.post("/api/v3/autosim/viewer", headers=KEY,
                           json={"run_id": run_id, "action": "stop"})
    assert response.status_code == 200


def test_viewer_refuses_an_unknown_run(pointed, client):
    response = client.post("/api/v3/autosim/viewer", headers=KEY,
                           json={"run_id": "run-nope"})
    assert response.status_code == 404


def _wait(client_api, run_id, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        _code, row = client_api.status(run_id)
        if row.get("status") in ("completed", "failed"):
            return row
        time.sleep(0.05)
    raise AssertionError("the fake run did not finish")


def test_handoff_writes_a_task_the_result_route_reads(pointed, client, tmp_path):
    _make_app(tmp_path)
    started = client.post("/api/v3/autosim/discover", headers=KEY,
                          json={"app": "toy", "dataset": "toy"}).json()
    run_id = started["run_id"]
    holder = service_mod.Client("http://127.0.0.1:%d" % pointed.port, pointed.token)
    assert _wait(holder, run_id)["status"] == "completed"
    response = client.post("/api/v3/autosim/handoff", headers=KEY,
                           json={"run_id": run_id})
    assert response.status_code == 200
    body = response.json()
    task_id = body["task_id"]
    assert task_id == "autosim-" + run_id
    task = tmp_path / "state" / "tasks" / task_id
    assert (task / "final" / "stage_output.md").is_file()
    result = client.get("/api/v3/result/" + task_id)
    assert result.status_code == 200
    output = result.json()["output"]
    assert "Open the full AutoSim viewer" in output
    assert "http://127.0.0.1:8781/" in output
    again = client.post("/api/v3/autosim/handoff", headers=KEY, json={"run_id": run_id})
    assert again.status_code == 409


def test_handoff_refuses_an_unknown_run(pointed, client):
    response = client.post("/api/v3/autosim/handoff", headers=KEY,
                           json={"run_id": "run-nope"})
    assert response.status_code == 404


def test_the_surface_ships_the_card_and_never_asks_for_a_token():
    surface = (Path(__file__).resolve().parents[1] / "gui" / "frontend" / "surfaces"
               / "surface-settings.js").read_text(encoding="utf-8")
    assert "Program discovery" in surface
    assert '"/api/v3/autosim/status"' in surface or "/autosim/status" in surface
    assert "X-AutoSim-Token" not in surface
    assert "PEERFORGE_AUTOSIM_TOKEN" not in surface


# ------------------------------------------------------------------ agent pin
def test_the_default_pin_is_inherit(client):
    body = client.get("/api/v3/autosim/agent").json()
    assert body["pin"]["mode"] == "inherit"
    assert body["resolved"]["ok"] is True
    assert body["resolved"]["agent"].startswith("pi:")


def test_an_unverified_model_needs_the_override(client):
    res = client.post("/api/v3/autosim/agent", headers=KEY, json={
        "mode": "model", "provider": "nvidia", "model": "not-in-any-record"})
    assert res.status_code == 409
    res = client.post("/api/v3/autosim/agent", headers=KEY, json={
        "mode": "model", "provider": "nvidia", "model": "not-in-any-record",
        "allow_unverified": True})
    assert res.status_code == 200
    assert res.json()["pin"]["mode"] == "model"


def test_a_disabled_pin_refuses_a_discovery(client, tmp_path):
    (tmp_path / "state" / "autosim" / "apps" / "toy").mkdir(parents=True)
    client.post("/api/v3/autosim/agent", headers=KEY, json={"mode": "disabled"})
    res = client.post("/api/v3/autosim/discover", headers=KEY, json={
        "app": "toy", "dataset": "damped_wave", "iterations": 1})
    assert res.status_code == 409
    assert res.json()["detail"]["error"] == "agent_unresolved"
