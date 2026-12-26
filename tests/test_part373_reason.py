"""Part 373 — the list says why a run stopped, not only what came of it.

Part 371 named what a run delivered and Part 372 put that word on every row.
Both stopped one sentence short: a row could read `placeholder` or `cancelled`
without ever saying *why*, so the operator opened the run to find out, or
guessed. Two records already hold the answer and neither reached the list:

* the queue writes `error` when it cancels, fails or blocks a run — a
  cancellation names the stage boundary it honoured ("cancelled before it
  started; no stage ran"), a failure names what ended it;
* ``_deliverable`` composes a sentence for every state it returns ("The final
  output is a fail-closed placeholder: the generate lane could not draft this
  task…"), which the run page showed and ``_with_checks`` threw away.

The rule this part adds is that the *recorded* reason wins over the composed
one, and that a run still in flight gets neither: "wrote no final output" is
the wrong sentence for a run that has not finished writing.
"""
import asyncio
import json

from gui.backend import main as service
from gui.backend.task_queue import PersistentTaskQueue


def _ledger(tmp_path, monkeypatch, rows):
    """Point the service at `rows`, with an empty queue and no worker slots."""
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    monkeypatch.setattr(service, "TASKS_DIR", tasks)

    class Queue:
        def list_tasks(self):
            return rows

        def workers(self):
            return {"slots": 2, "busy": 0}

    monkeypatch.setattr(service, "_queue", lambda: Queue())
    return tasks


def _run(tasks, task_id, body, exit_code):
    task_dir = tasks / task_id
    (task_dir / "final").mkdir(parents=True)
    (task_dir / "verification").mkdir()
    (task_dir / "final" / "stage_output.md").write_text(body, encoding="utf-8")
    (task_dir / "verification" / "a_s0_r1.json").write_text(
        json.dumps({"agent_id": "a", "pytest": exit_code}), encoding="utf-8")


PLACEHOLDER = "Fail-closed stub: the harness could not draft this task"


def _rows(payload):
    return {row["task_id"]: row for row in payload["runs"]}


# ------------------------------------------------------------- why it stopped

def test_a_cancelled_run_says_why_in_the_list(tmp_path, monkeypatch):
    """The queue's own reason is the one shown: it names what actually happened."""
    tasks = _ledger(tmp_path, monkeypatch, [
        {"task_id": "stop", "status": "cancelled",
         "error": "cancelled before it started; no stage ran",
         "created_at": "2026-01-01T00:00:00Z"}])
    _run(tasks, "stop", "def solve():\n    return 1\n", 0)

    row = _rows(asyncio.run(service.get_runs()))["stop"]

    assert row["status"] == "cancelled"
    assert row["outcome"]["note"] == "cancelled before it started; no stage ran"
    assert row["outcome"]["source"] == "queue", "the line is the run's own record"


def test_the_recorded_reason_wins_over_the_composed_one(tmp_path, monkeypatch):
    """A failed run whose output is a placeholder keeps its own error text."""
    tasks = _ledger(tmp_path, monkeypatch, [
        {"task_id": "boom", "status": "failed", "error": "Traceback: no such file",
         "created_at": "2026-01-01T00:00:00Z"}])
    _run(tasks, "boom", PLACEHOLDER, 1)

    row = _rows(asyncio.run(service.get_runs()))["boom"]

    assert row["outcome"]["state"] == "placeholder"
    assert row["outcome"]["note"] == "Traceback: no such file"
    assert row["outcome"]["source"] == "queue"


def test_a_placeholder_with_no_error_explains_itself(tmp_path, monkeypatch):
    """Nothing was recorded against the run, so the deliverable's sentence is used."""
    tasks = _ledger(tmp_path, monkeypatch, [
        {"task_id": "stub", "status": "winner_selected", "error": None,
         "created_at": "2026-01-01T00:00:00Z"}])
    _run(tasks, "stub", PLACEHOLDER, 1)

    row = _rows(asyncio.run(service.get_runs()))["stub"]

    assert row["outcome"]["state"] == "placeholder"
    assert row["outcome"]["note"].startswith(
        "The final output is a fail-closed placeholder")
    assert row["outcome"]["source"] == "deliverable", (
        "composed, so the list keeps it on hover rather than as a line")


def test_a_delivered_run_carries_no_reason_line(tmp_path, monkeypatch):
    """`output · checks pass` is the whole sentence; a restatement is noise."""
    tasks = _ledger(tmp_path, monkeypatch, [
        {"task_id": "real", "status": "completed", "error": None,
         "created_at": "2026-01-01T00:00:00Z"}])
    _run(tasks, "real", "def solve():\n    return 1\n", 0)

    row = _rows(asyncio.run(service.get_runs()))["real"]

    assert row["outcome"]["state"] == "ok"
    assert row["outcome"]["note"] is None
    assert row["outcome"]["source"] is None


def test_a_running_row_is_not_told_it_wrote_nothing(tmp_path, monkeypatch):
    """A run in flight has no final file yet, which is not a finding."""
    tasks = _ledger(tmp_path, monkeypatch, [
        {"task_id": "live", "status": "running", "error": None,
         "created_at": "2026-01-01T00:00:00Z"}])

    row = _rows(asyncio.run(service.get_runs()))["live"]

    assert row["live"] is True
    assert row["outcome"]["note"] is None
    assert row["outcome"]["source"] is None


# ----------------------------------------------------------- the queue's record

def test_a_cancellation_records_whether_a_stage_ran(tmp_path, monkeypatch):
    """`cancelled` alone cannot say that; the queue writes the reason with it."""
    queue = PersistentTaskQueue(db_path=tmp_path / "tasks.db",
                                tasks_dir=tmp_path / "tasks", max_workers=1)
    monkeypatch.setattr(queue._executor, "submit", lambda *a, **k: None)
    try:
        queue.enqueue("q1", "a thing to do")
        queue.kill_task("q1")
        row = queue.list_tasks()[0]
        assert row["status"] == "cancelled"
        assert row["error"] == "cancelled before it started; no stage ran"
    finally:
        queue.close()



def test_a_run_cancelled_before_its_first_stage_does_not_claim_one(tmp_path, monkeypatch):
    """`running` is set when a worker picks the row up, not when a stage begins.

    Measured live: a run stopped two seconds after queueing answered `was:
    running` and had written nothing but the queue event, so the "stage in
    flight keeps its files" sentence described a stage that never started.
    """
    queue = PersistentTaskQueue(db_path=tmp_path / "tasks.db",
                                tasks_dir=tmp_path / "tasks", max_workers=1)
    monkeypatch.setattr(queue._executor, "submit", lambda *a, **k: None)
    try:
        queue.enqueue("r1", "a thing to do")
        with queue._lock:
            queue._db.execute("UPDATE tasks SET status='running' WHERE task_id=?",
                              ("r1",))
            queue._db.commit()
        queue.kill_task("r1")
        row = queue.list_tasks()[0]
        assert row["status"] == "cancelled"
        assert row["error"] == ("cancelled by the operator before the first stage "
                                "began; nothing ran")
    finally:
        queue.close()


def test_a_run_cancelled_mid_stage_says_the_stage_keeps_its_files(tmp_path, monkeypatch):
    queue = PersistentTaskQueue(db_path=tmp_path / "tasks.db",
                                tasks_dir=tmp_path / "tasks", max_workers=1)
    monkeypatch.setattr(queue._executor, "submit", lambda *a, **k: None)
    try:
        queue.enqueue("r2", "a thing to do")
        events = tmp_path / "tasks" / "r2" / "events.jsonl"
        events.parent.mkdir(parents=True, exist_ok=True)
        events.write_text('{"type": "node_transition", "node": "S0_VERIFY_R1"}\n',
                          encoding="utf-8")
        with queue._lock:
            queue._db.execute("UPDATE tasks SET status='running' WHERE task_id=?",
                              ("r2",))
            queue._db.commit()
        queue.kill_task("r2")
        row = queue.list_tasks()[0]
        assert row["error"] == ("cancelled by the operator; the stage in flight "
                                "keeps its files")
    finally:
        queue.close()

def test_a_recovered_run_says_it_was_interrupted(tmp_path, monkeypatch):
    """`recover()` marks a stale row; the mark now carries a reason too."""
    queue = PersistentTaskQueue(db_path=tmp_path / "tasks.db",
                                tasks_dir=tmp_path / "tasks", max_workers=1)
    monkeypatch.setattr(queue._executor, "submit", lambda *a, **k: None)
    try:
        queue.enqueue("r1", "left running by a dead process")
        queue._set_status("r1", "running")

        assert queue.recover() == 1

        row = queue.list_tasks()[0]
        assert row["status"] == "interrupted"
        assert row["error"] == (
            "interrupted: the process running this stopped before it finished")

        queue.enqueue("done", "already finished")
        queue._set_status("done", "completed")
        assert queue.recover() == 0, "a finished run is not touched by recovery"
    finally:
        queue.close()


def test_the_queue_hands_the_reason_to_the_list(tmp_path, monkeypatch):
    """`error` is what the queue wrote; the list used to drop it on the floor."""
    queue = PersistentTaskQueue(db_path=tmp_path / "tasks.db",
                                tasks_dir=tmp_path / "tasks", max_workers=1)
    monkeypatch.setattr(queue._executor, "submit", lambda *a, **k: None)
    try:
        queue.enqueue("t1", "a thing to do")
        assert queue.list_tasks()[0]["error"] is None

        queue._set_status("t1", "failed", error="the generate lane wrote nothing")

        assert queue.list_tasks()[0]["error"] == "the generate lane wrote nothing"
        assert queue.list_tasks()[0]["status"] == "failed"
    finally:
        queue.close()


# ------------------------------------------------------------ the list shows it

def test_the_list_renders_the_reason_under_the_word():
    source = (service.FRONTEND_DIR / "surfaces" / "surface-runs.js").read_text(encoding="utf-8")

    assert "pf-outcome__why" in source
    assert "o.note" in source, "the row's note is what the second line renders"
    assert 'o.source === "queue"' in source, (
        "only the queue's own record earns a line; a composed sentence is the same "
        "on every placeholder row")
    assert "why ? checks + \" · \" + why : checks" in source, (
        "the whole sentence is on the word's title even when no line is drawn")


def test_the_reason_line_is_bounded_and_keeps_the_tone():
    css = (service.FRONTEND_DIR / "shell" / "shell.css").read_text(encoding="utf-8")

    assert ".pf-outcome__why" in css
    assert "max-width" in css.split(".pf-outcome__why", 1)[1].split("}", 1)[0]
    for tone in ("ok", "warn", "fail", "muted"):
        assert '.pf-outcome[data-tone="%s"]' % tone in css
