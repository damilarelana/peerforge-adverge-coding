"""The coding console's runtime endpoint: latest-run replay for the status strip."""
from __future__ import annotations

import asyncio
import json

from gui.backend import main as server


def _events(tmp_path, task="run-1"):
    directory = tmp_path / "tasks" / task / "runtime"
    directory.mkdir(parents=True)
    path = directory / "events.jsonl"
    rows = [
        {"event": "unit_created", "id": "job-1", "kind": "job",
         "owner": task, "label": "item 001", "state": "queued"},
        {"event": "unit_started", "id": "job-1", "kind": "job",
         "owner": task, "label": "item 001", "state": "running"},
    ]
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n",
                    encoding="utf-8")


def test_the_endpoint_replays_the_latest_run(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(server, "TASKS_DIR", tmp_path / "tasks")
    _events(tmp_path)
    payload = asyncio.run(server.get_runtime_status())
    assert payload["task"] == "run-1"
    assert payload["runtime"]["live"] == 1
    assert payload["status_line"] == "1 background job"


def test_the_endpoint_is_idle_without_runs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(server, "TASKS_DIR", tmp_path / "tasks")
    payload = asyncio.run(server.get_runtime_status())
    assert payload["status_line"] == "idle"
