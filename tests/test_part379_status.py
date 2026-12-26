"""PART 379 status surface — the Work destination's chain view.

`GET /api/v3/sequential/status` is a read-only projection over the chain
records (`seq.json`, `seq/handoff.json`, `result.json`), never over a queue or a
second summary. The payload is the shape the Work surface renders:

    {task_id, mode, status, stop_reason, spawned_harnesses, skipped_harnesses,
     steps: [{n, agent, decision, commit, lift, error}], winner, error,
     failed_step, running}

A missing `task_id` means "the most recent chain"; no chain at all is `idle`,
not a 404. `running` is measured (the cross-process chain slot's payload), not
inferred from a missing file.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

HERE = Path(__file__).resolve().parent
for candidate in (HERE, HERE.parent):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from part379_helpers import make_repo  # noqa: E402

from gui.backend import main as service  # noqa: E402

STEP_KEYS = {"n", "agent", "decision", "commit", "lift", "error"}
PAYLOAD_KEYS = {"task_id", "mode", "status", "stop_reason",
                "spawned_harnesses", "skipped_harnesses", "steps", "winner",
                "promoted", "error", "failed_step", "running"}


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "ledger"))
    monkeypatch.setenv("ADVERGE_SOURCES_DIR", str(tmp_path / "sources"))
    service.IDEMPOTENCY.clear()
    with TestClient(service.app) as test_client:
        yield test_client


def _chain(tmp_path, monkeypatch, *, task_id="task-1", scenarios=None,
           modes=None, verify="plain"):
    """Run a real chain inside a temp repo and point the route at its records."""
    repo = make_repo(tmp_path, scenarios=scenarios or {
        "hermes": {"append": ["DONE"]},
        "omp": {"append": ["DONE"]},
    }, verify=verify)
    monkeypatch.setattr(service, "TASKS_DIR", repo.root / "tasks")
    result = repo.run(task_id=task_id, sequence=["hermes", "omp"],
                      modes=modes or {}, task_dir=repo.root / "tasks" / task_id)
    return repo, result


def test_no_chain_at_all_is_idle_not_an_error(client, tmp_path, monkeypatch):
    monkeypatch.setattr(service, "TASKS_DIR", tmp_path / "empty-tasks")
    response = client.get("/api/v3/sequential/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "idle"
    assert payload["task_id"] is None
    assert payload["mode"] == "swarm_sequential"
    assert payload["steps"] == []
    assert payload["running"] is False
    assert set(payload) == PAYLOAD_KEYS


def test_an_unknown_task_is_404(client, tmp_path, monkeypatch):
    monkeypatch.setattr(service, "TASKS_DIR", tmp_path / "empty-tasks")
    response = client.get("/api/v3/sequential/status?task_id=no-such-task")
    assert response.status_code == 404


def test_a_completed_chain_returns_the_rendered_payload(client, tmp_path,
                                                        monkeypatch):
    repo, result = _chain(tmp_path, monkeypatch)
    response = client.get("/api/v3/sequential/status?task_id=task-1")
    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == PAYLOAD_KEYS
    assert payload["task_id"] == "task-1"
    assert payload["mode"] == "swarm_sequential"
    assert payload["status"] == "completed"
    assert payload["stop_reason"] is None
    assert payload["spawned_harnesses"] == 2
    assert payload["skipped_harnesses"] == 0
    assert payload["winner"] is None, "a sequential chain has no winning harness"
    assert payload["promoted"]["commit"] == result["promoted"]["commit"]
    assert payload["promoted"]["step"] == 2
    assert payload["failed_step"] is None
    assert payload["running"] is False
    assert [row["n"] for row in payload["steps"]] == [1, 2]
    for row in payload["steps"]:
        assert set(row) == STEP_KEYS
        assert row["decision"] == "accepted"
        assert row["agent"] == "hermes" or row["agent"] == "omp"
        assert row["commit"]
    assert payload["steps"][0]["agent"] == "hermes"


def test_the_latest_chain_is_returned_without_a_task_id(client, tmp_path,
                                                        monkeypatch):
    repo = make_repo(tmp_path, scenarios={"hermes": {"append": ["DONE"]},
                                          "omp": {"append": ["DONE"]}})
    monkeypatch.setattr(service, "TASKS_DIR", repo.root / "tasks")
    repo.run(task_id="task-1", sequence=["hermes", "omp"],
             task_dir=repo.root / "tasks" / "task-1")
    repo.run(task_id="task-2", sequence=["hermes", "omp"],
             task_dir=repo.root / "tasks" / "task-2")
    payload = client.get("/api/v3/sequential/status").json()
    assert payload["task_id"] == "task-2"


def test_a_failed_step_is_named_in_the_payload(client, tmp_path, monkeypatch):
    repo, _result = _chain(tmp_path, monkeypatch, scenarios={
        "hermes": {"append": ["DONE"]},
        "omp": {"append": ["DONE"], "exit": 1},
    })
    payload = client.get("/api/v3/sequential/status?task_id=task-1").json()
    assert payload["steps"][1]["decision"] == "failed"
    assert payload["failed_step"] == 2
    assert payload["error"]
    assert payload["status"] in ("completed", "no_lift", "no_improvement")


def test_health_skipped_steps_are_counted_and_rendered(client, tmp_path,
                                                       monkeypatch):
    repo = make_repo(tmp_path, scenarios={"hermes": {"append": ["DONE"]},
                                          "omp": {"append": ["DONE"]}})
    for row in repo.config["agents"]:
        row["health_check"] = "exit 1"
    monkeypatch.setattr(service, "TASKS_DIR", repo.root / "tasks")
    repo.run(task_id="task-1", sequence=["hermes", "omp"],
             modes={"on_unhealthy_at_launch": "skip"},
             task_dir=repo.root / "tasks" / "task-1")
    payload = client.get("/api/v3/sequential/status?task_id=task-1").json()
    assert payload["status"] == "skipped"
    assert payload["stop_reason"] == "health_skipped"
    assert payload["spawned_harnesses"] == 0
    assert payload["skipped_harnesses"] == 2
    assert [row["decision"] for row in payload["steps"]] == ["skipped",
                                                             "skipped"]


def test_a_held_chain_slot_reads_as_running(client, tmp_path, monkeypatch):
    repo = make_repo(tmp_path, scenarios={"hermes": {"append": ["DONE"]},
                                          "omp": {"append": ["DONE"]}})
    monkeypatch.setattr(service, "TASKS_DIR", repo.root / "tasks")
    # A snapshot without a run status is what an in-flight chain leaves behind.
    task_dir = repo.root / "tasks" / "task-1"
    (task_dir / "seq").mkdir(parents=True)
    (task_dir / "seq.json").write_text(json.dumps({
        "schema_version": 1, "task_id": "task-1", "mode": "swarm_sequential",
        "sequence": ["hermes", "omp"], "settings": {},
    }), encoding="utf-8")
    from adverge.runner import chain_lock

    handle = chain_lock.acquire(service.REPO_ROOT, 4, task_id="task-1",
                                wait_s=5.0)
    assert handle is not None
    try:
        payload = client.get("/api/v3/sequential/status?task_id=task-1").json()
    finally:
        handle.release()
    assert payload["running"] is True
    assert payload["status"] == "running"
    assert payload["steps"] == []


def test_a_snapshot_without_a_status_and_no_slot_is_interrupted(client, tmp_path,
                                                                monkeypatch):
    repo = make_repo(tmp_path)
    monkeypatch.setattr(service, "TASKS_DIR", repo.root / "tasks")
    task_dir = repo.root / "tasks" / "task-1"
    (task_dir / "seq").mkdir(parents=True)
    (task_dir / "seq.json").write_text(json.dumps({
        "schema_version": 1, "task_id": "task-1", "mode": "swarm_sequential",
        "settings": {},
    }), encoding="utf-8")
    payload = client.get("/api/v3/sequential/status?task_id=task-1").json()
    assert payload["status"] == "interrupted"
    assert payload["running"] is False


def test_an_invalid_task_id_is_refused(client, tmp_path, monkeypatch):
    monkeypatch.setattr(service, "TASKS_DIR", tmp_path / "empty-tasks")
    response = client.get("/api/v3/sequential/status?task_id=../escape")
    assert response.status_code in (404, 422)
