"""Part 372 — a run says where it is, what it delivered, and can be stopped.

Part 371 made a finished run state what it produced. That still left three
questions the console could not answer before the operator opened a run:

* **Where is it?** The list had a status and a terminal duration, so a row in
  flight showed `0s` and nothing else, and a queued row showed nothing at all.
  Both facts exist — the run's own ``execugraph.json`` records the node it is
  in, and the queue knows how many workers are busy — so the list reads them
  instead of guessing.
* **Did anything come out of it?** ``winner_selected`` beside a placeholder is
  Part 371's finding; the same finding in a hundred-row history is a list that
  reads as a hundred attempts at the work. ``outcome`` puts one word on each
  row, and ``_run_summary`` counts them from the same rows so the tally and the
  line items cannot disagree.
* **What if it is stuck?** The run page had a Stop control; the list had
  nothing, and ``POST /stop`` answered ``stopped`` even when the row it touched
  read ``winner_selected``. The route now refuses a run that already ended and
  names its status, and the queue honours a cancel at two real places: before
  the first stage, and at any stage boundary the orchestrator announces.
"""

def _repo_root():
    """The application root: the directory that holds the suite and the code.

    Before the four-root move the checkout root and the application root were the
    same directory, so a module could name either and stay correct. They are now
    different: this returns `development/code`, which is where `adverge/`, `gui/`,
    `scripts/` and `tests/` live. A path that belongs to the repository root
    (`design/`, `.github/`, `README.md`, `releases/`) resolves through `CHECKOUT`.
    """
    _Path = __import__("pathlib").Path
    _file = _Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "pytest.ini").is_file() and (_candidate / "tests").is_dir():
            return _candidate
    return _file.parents[1]


import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from gui.backend import main as service
from gui.backend.task_queue import PersistentTaskQueue

KEY = {"Authorization": "Bearer test-key"}


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("ADVERGE_API_KEY", "test-key")
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "ledger"))
    monkeypatch.setenv("ADVERGE_SOURCES_DIR", str(tmp_path / "sources"))
    service.IDEMPOTENCY.clear()
    with TestClient(service.app) as test_client:
        yield test_client


# --------------------------------------------------------------------- step

def test_step_reports_the_active_node_then_the_last_completed_one():
    row = {"progress": [
        {"node": "START", "status": "completed"},
        {"node": "INGESTION", "status": "completed"},
        {"node": "EVALUATION", "status": "active"},
        {"node": "FINAL_OUTPUT", "status": None},
    ]}

    step = service._step_of(row)

    assert step == {"index": 3, "total": 4, "node": "EVALUATION", "status": "active"}

    row["progress"][2]["status"] = "completed"
    assert service._step_of(row)["index"] == 3
    assert service._step_of(row)["node"] == "EVALUATION"


def test_no_graph_means_no_step_rather_than_zero_of_zero():
    assert service._step_of({"progress": []}) is None
    assert service._step_of({}) is None


# ------------------------------------------------------------------ outcome

def test_a_row_carries_its_outcome_and_the_summary_counts_it(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "TASKS_DIR", tmp_path)
    for task_id, body, exit_code in (
            ("real", "def solve():\n    return 1\n", 0),
            ("stub", "Fail-closed stub: the harness could not draft this task", 1),
    ):
        (tmp_path / task_id / "final").mkdir(parents=True)
        (tmp_path / task_id / "verification").mkdir()
        (tmp_path / task_id / "final" / "stage_output.md").write_text(
            body, encoding="utf-8")
        (tmp_path / task_id / "verification" / "a_s0_r1.json").write_text(
            json.dumps({"agent_id": "a", "pytest": exit_code}), encoding="utf-8")

    class Queue:
        def list_tasks(self):
            return [{"task_id": "real", "status": "completed", "created_at": "2026-01-01T00:00:00Z"},
                    {"task_id": "stub", "status": "winner_selected", "created_at": "2026-01-01T00:00:01Z",
                     "progress": [{"node": "DEBATE", "status": "completed"}]}]

        def workers(self):
            return {"slots": 2, "busy": 0}

    monkeypatch.setattr(service, "_queue", lambda: Queue())

    payload = asyncio.run(service.get_runs())
    rows = {row["task_id"]: row for row in payload["runs"]}

    assert rows["real"]["outcome"]["state"] == "ok"
    assert rows["stub"]["outcome"]["state"] == "placeholder"
    assert rows["stub"]["outcome"]["label"] == "placeholder"

    summary = payload["summary"]
    assert summary["runs"] == 2
    assert summary["outcomes"]["ok"] == 1
    assert summary["outcomes"]["placeholder"] == 1
    assert summary["checks"] == {"passed": 1, "total": 2}


def test_a_queued_row_says_what_it_waits_for(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "TASKS_DIR", tmp_path)

    class Queue:
        def list_tasks(self):
            return [
                {"task_id": "later", "status": "queued", "created_at": "2026-01-01T00:00:02Z"},
                {"task_id": "first", "status": "queued", "created_at": "2026-01-01T00:00:01Z"},
            ]

        def workers(self):
            return {"slots": 2, "busy": 2}

    monkeypatch.setattr(service, "_queue", lambda: Queue())

    rows = asyncio.run(service.get_runs())["runs"]

    waiting = {row["task_id"]: row["waiting"] for row in rows}
    assert waiting["first"] == {"workers": {"slots": 2, "busy": 2}, "position": 1}
    assert waiting["later"]["position"] == 2
    assert all(row["live"] is True for row in rows), "a queued run has not ended"


def test_a_live_row_reports_time_since_submission_not_a_zero_duration(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "TASKS_DIR", tmp_path)

    class Queue:
        def list_tasks(self):
            return [{"task_id": "run", "status": "running",
                     "created_at": "2020-01-01T00:00:00Z", "duration_ms": 0}]

        def workers(self):
            return {"slots": 2, "busy": 1}

    monkeypatch.setattr(service, "_queue", lambda: Queue())
    row = asyncio.run(service.get_runs())["runs"][0]

    assert row["live"] is True
    assert row["elapsed_ms"] > 1000 * 60 * 60, "a running row must show elapsed time"


# ------------------------------------------------------------------- cancel

def test_stopping_a_finished_run_is_refused_with_its_status(client, tmp_path, monkeypatch):
    monkeypatch.setattr(service, "TASKS_DIR", tmp_path)
    task_id = "9f288073-ce83-4709-80cc-2ff4bba59a6e"
    (tmp_path / task_id).mkdir(parents=True)

    class Queue:
        def get_task_state(self, requested):
            return {"task_id": requested, "status": "winner_selected"}

        def kill_task(self, requested):  # pragma: no cover - must not be reached
            raise AssertionError("a finished run must not be touched")

    monkeypatch.setattr(service, "_queue", lambda: Queue())

    response = client.post("/api/v3/stop/" + task_id, headers=KEY)

    assert response.status_code == 409
    assert "winner_selected" in response.json()["detail"]


def test_stopping_a_queued_run_names_the_status_it_wrote(client, tmp_path, monkeypatch):
    monkeypatch.setattr(service, "TASKS_DIR", tmp_path)
    task_id = "queued-run"
    (tmp_path / task_id).mkdir(parents=True)
    killed = []

    class Queue:
        def get_task_state(self, requested):
            return {"task_id": requested, "status": "queued"}

        def kill_task(self, requested):
            killed.append(requested)
            return True

    monkeypatch.setattr(service, "_queue", lambda: Queue())

    payload = client.post("/api/v3/stop/" + task_id, headers=KEY).json()

    assert killed == [task_id]
    assert payload["status"] == "cancelled"
    assert payload["was"] == "queued"
    assert "no stage ran" in payload["note"]


def _queue_that_does_not_start(tmp_path, monkeypatch):
    """A real queue whose executor never picks work up, so the test owns timing."""
    queue = PersistentTaskQueue(db_path=tmp_path / "tasks.db",
                                tasks_dir=tmp_path / "tasks", max_workers=1)
    monkeypatch.setattr(queue._executor, "submit", lambda *args, **kwargs: None)
    return queue


def test_cancelling_a_queued_task_never_starts_it(tmp_path, monkeypatch):
    queue = _queue_that_does_not_start(tmp_path, monkeypatch)
    ran = []
    monkeypatch.setattr("adverge.orchestrator.run_pipeline",
                        lambda *args, **kwargs: ran.append(args) or {"status": "completed"})

    queue.enqueue("t1", "do a thing")
    queue.kill_task("t1")
    # The worker body the executor would have run, after the cancellation.
    queue._run("t1", "do a thing", {})

    state = queue.get_task_state("t1")
    assert state["status"] == "cancelled"
    assert ran == [], "a cancelled submission must not reach the pipeline"
    assert (tmp_path / "tasks" / "t1" / "cancel.requested").exists()
    queue.close()


def test_kill_task_writes_the_marker_before_it_marks_the_row(tmp_path, monkeypatch):
    queue = _queue_that_does_not_start(tmp_path, monkeypatch)
    queue.enqueue("t2", "another thing")
    assert not (tmp_path / "tasks" / "t2" / "cancel.requested").exists()

    queue.kill_task("t2")

    assert (tmp_path / "tasks" / "t2" / "cancel.requested").exists()
    assert queue.kill_task("never-seen") is False
    queue.close()


# ------------------------------------------------------- stage-boundary stop

def test_the_transition_guard_raises_after_announcing_the_stage(tmp_path):
    from adverge.orchestrator import RunCancelled, _transition

    announce = _transition(tmp_path)
    announce({"type": "node_transition", "node": "START", "status": "completed"})

    (tmp_path / "cancel.requested").write_text("now\n", encoding="utf-8")

    with pytest.raises(RunCancelled) as raised:
        announce({"type": "node_transition", "node": "INGESTION", "status": "completed"})

    assert "INGESTION" in str(raised.value)
    events = [json.loads(line) for line in
              (tmp_path / "events.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    assert events[0]["node"] == "START"
    assert events[-1]["type"] == "run_cancelled"


def test_a_cancellation_cannot_be_swallowed_by_a_stage_handler():
    from adverge.orchestrator import RunCancelled

    # The pipeline wraps most stage bodies in `except Exception`; a cancellation
    # derived from Exception would be caught there and the run would continue.
    assert issubclass(RunCancelled, BaseException)
    assert not issubclass(RunCancelled, Exception)


# ------------------------------------------------------------------- the UI

def test_the_runs_table_states_outcome_and_offers_a_cancel():
    from pathlib import Path
    source = (_repo_root()
              / "gui" / "frontend" / "surfaces" / "surface-runs.js").read_text(encoding="utf-8")

    assert "key: \"outcome\", label: \"Outcome\"" in source
    assert "Stop run" in source
    assert "cancelRun" in source
    assert "waiting for a worker" in source
    assert "pf-outcome" in source


def test_the_outcome_colour_language_is_defined_once():
    from pathlib import Path
    css = (_repo_root()
           / "gui" / "frontend" / "shell" / "shell.css").read_text(encoding="utf-8")

    for tone in ("ok", "warn", "fail", "muted"):
        assert '.pf-outcome[data-tone="%s"]' % tone in css
