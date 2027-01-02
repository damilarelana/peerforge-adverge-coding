"""Service startup recovers interrupted coding runs from the durable queue."""
from __future__ import annotations

from gui.backend.task_queue import PersistentTaskQueue


def test_recover_and_restart_requeues_with_handoff_and_caps(tmp_path, monkeypatch):
    queue = PersistentTaskQueue(db_path=tmp_path / "tasks.db",
                                tasks_dir=tmp_path / "tasks", max_workers=1)
    submitted = []
    monkeypatch.setattr(queue._executor, "submit",
                        lambda *args, **kwargs: submitted.append((args, kwargs)))
    try:
        queue.enqueue("r1", "resume this run", {"mode": "swarm_solo"})
        queue._set_status("r1", "running")
        submitted.clear()

        result = queue.recover_and_restart()
        assert result == {"requeued": 1, "exhausted": 0}
        row = queue.list_tasks()[0]
        assert row["status"] == "queued"
        assert row["restart_count"] == 1
        assert len(submitted) == 1
        assert submitted[0][0][1] == "r1"
        assert submitted[0][0][3]["resume_from_handoff"] is True

        queue.enqueue("done", "already terminal")
        queue._set_status("done", "completed")
        assert queue.recover_and_restart() == {"requeued": 1, "exhausted": 0}

        # The restarted row is requeued again until the bounded restart cap.
        queue._set_status("r1", "running")
        with queue._lock:
            queue._db.execute("UPDATE tasks SET restart_count=3 WHERE task_id='r1'")
            queue._db.commit()
        capped = queue.recover_and_restart(max_restarts=3)
        assert capped == {"requeued": 0, "exhausted": 1}
        rows = {row["task_id"]: row for row in queue.list_tasks()}
        assert rows["r1"]["status"] == "interrupted"
        assert "auto-restart limit" in rows["r1"]["error"]
    finally:
        queue.close()


def test_queue_worker_auto_retries_a_failed_pipeline(tmp_path, monkeypatch):
    queue = PersistentTaskQueue(db_path=tmp_path / "tasks.db",
                                tasks_dir=tmp_path / "tasks", max_workers=1)
    monkeypatch.setattr(queue._executor, "submit", lambda *a, **k: None)
    calls = []

    def fake_pipeline(task_id, description, session_config, base_dir=None):
        calls.append(dict(session_config))
        if len(calls) == 1:
            return {"status": "failed", "error": "connection reset"}
        return {"status": "completed"}

    monkeypatch.setattr("adverge.orchestrator.run_pipeline", fake_pipeline)
    try:
        queue.enqueue("retry-1", "retry a failed call", {"mode": "swarm_solo"})
        queue._run("retry-1", "retry a failed call", {"mode": "swarm_solo"})
        state = queue.get_task_state("retry-1")
        assert state["status"] == "completed"
        assert len(calls) == 2
        assert calls[1].get("resume_from_handoff") is True
        assert queue.list_tasks()[0]["restart_count"] == 1
    finally:
        queue.close()
