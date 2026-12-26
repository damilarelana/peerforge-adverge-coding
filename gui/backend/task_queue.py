"""Persistent task queue for the service layer (Part 13, UIX-10).

SQLite is the queue of record; task artefacts stay on disk under ``tasks/``.
The queue is bounded (default 100) and a submission past the bound is refused
with ``queue_full`` rather than silently dropped. Recovery marks tasks that
were running when the process died as ``interrupted`` — it never guesses they
succeeded.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, Optional

from adverge import timeutil

MAX_QUEUE_DEPTH = 100


class PersistentTaskQueue:
    def __init__(self, db_path: Path | str = "ledger/tasks.db",
                 tasks_dir: Path | str = "tasks", max_workers: int = 2,
                 max_depth: int = MAX_QUEUE_DEPTH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.tasks_dir = Path(tasks_dir)
        self.max_depth = max_depth
        self.max_workers = max_workers
        self._active = 0
        self._lock = threading.RLock()
        self._db = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._executor = ThreadPoolExecutor(max_workers=max_workers,
                                            thread_name_prefix="adverge-run")
        self._cancelled: set[str] = set()
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._db.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    task_id TEXT PRIMARY KEY,
                    description TEXT NOT NULL,
                    session_config TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    error TEXT,
                    restart_count INTEGER NOT NULL DEFAULT 0
                )""")
            columns = {row["name"] for row in self._db.execute(
                "PRAGMA table_info(tasks)").fetchall()}
            if "restart_count" not in columns:
                self._db.execute(
                    "ALTER TABLE tasks ADD COLUMN restart_count INTEGER NOT NULL DEFAULT 0")
            self._db.commit()

    # ------------------------------------------------------------- submit
    def depth(self) -> int:
        with self._lock:
            row = self._db.execute(
                "SELECT COUNT(*) AS n FROM tasks WHERE status IN ('queued','running')"
            ).fetchone()
            return int(row["n"]) if row else 0

    def enqueue(self, task_id: str, task_description: str,
                session_config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if self.depth() >= self.max_depth:
            raise QueueFull("queue depth %d >= %d" % (self.depth(), self.max_depth))
        now = timeutil.iso()
        with self._lock:
            self._db.execute(
                "INSERT OR REPLACE INTO tasks "
                "(task_id, description, session_config, status, created_at, "
                "updated_at, error, restart_count) VALUES (?,?,?,?,?,?,?,?)",
                (task_id, task_description,
                 json.dumps(session_config or {}, sort_keys=True),
                 "queued", now, now, None, 0))
            self._db.commit()
        self._executor.submit(self._run, task_id, task_description, session_config or {})
        return {"task_id": task_id, "status": "queued"}

    def _run(self, task_id: str, description: str,
             session_config: Dict[str, Any]) -> None:
        """Run one task on a worker slot, and stop when told to.

        A cancellation is honoured at two places and nowhere else, because a
        run that keeps drafting after "stop" is worse than no stop control:
        before the first stage (the submission never begins) and at any stage
        boundary the orchestrator announces (the stage in flight finishes and
        its files are kept).
        """
        if task_id in self._cancelled:
            self._set_status(task_id, "cancelled",
                             error="cancelled before it started; no stage ran")
            return
        self._set_status(task_id, "running")
        self._mark_active(1)
        try:
            from adverge.orchestrator import RunCancelled, run_pipeline
            while True:
                try:
                    result = run_pipeline(task_id, description, session_config,
                                          base_dir=self.tasks_dir)
                except RunCancelled as stop:
                    self._set_status(task_id, "cancelled", error=str(stop))
                    return
                except Exception as exc:  # a crash is retried with the same bound
                    if task_id not in self._cancelled and self._record_retry(
                            task_id, session_config,
                            "%s: %s" % (type(exc).__name__, exc)):
                        continue
                    self._set_status(task_id, "failed",
                                     error="%s: %s" % (type(exc).__name__, exc))
                    return
                status = str(result.get("status", "failed"))
                if task_id in self._cancelled:
                    status = "cancelled"
                error = result.get("error")
                if status in ("failed", "error") and task_id not in self._cancelled:
                    if self._record_retry(task_id, session_config, error):
                        continue
                self._set_status(task_id, status, error=error)
                return
        finally:
            self._mark_active(-1)

    def _record_retry(self, task_id: str, session_config: Dict[str, Any],
                      reason: Any, max_restarts: int = 3) -> int:
        """Record one automatic retry; returns the new attempt count or 0."""
        if task_id in self._cancelled:
            return 0
        with self._lock:
            row = self._db.execute(
                "SELECT restart_count FROM tasks WHERE task_id=?",
                (task_id,)).fetchone()
            if row is None:
                return 0
            count = int(row["restart_count"] or 0)
            if count >= int(max_restarts):
                return 0
            session_config["resume_from_handoff"] = True
            self._db.execute(
                "UPDATE tasks SET status='running', updated_at=?, error=?, "
                "session_config=?, restart_count=? WHERE task_id=?",
                (timeutil.iso(),
                 "auto-retrying after interruption: %s" % (reason or "failed"),
                 json.dumps(session_config, sort_keys=True), count + 1, task_id))
            self._db.commit()
            return count + 1

    def _mark_active(self, delta: int) -> None:
        with self._lock:
            self._active = max(0, self._active + delta)

    def workers(self) -> Dict[str, int]:
        """How many worker slots exist and how many are inside a run.

        A queued row is not mysterious: it waits because every slot is busy.
        The console can only say that if the queue will count.
        """
        with self._lock:
            return {"slots": self.max_workers, "busy": self._active}

    def _set_status(self, task_id: str, status: str, error: str = "") -> None:
        with self._lock:
            self._db.execute(
                "UPDATE tasks SET status=?, updated_at=?, error=? WHERE task_id=?",
                (status, timeutil.iso(), error or None, task_id))
            self._db.commit()

    # ------------------------------------------------------------- inspect
    def get_task_state(self, task_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._db.execute("SELECT * FROM tasks WHERE task_id=?",
                                   (task_id,)).fetchone()
        task_dir = self.tasks_dir / task_id
        if row is None and not task_dir.exists():
            return None
        state: Dict[str, Any] = {
            "task_id": task_id,
            "status": row["status"] if row else "unknown",
            "mode": None, "progress": [], "cost_usd": 0.0,
        }
        if row:
            state["mode"] = json.loads(row["session_config"] or "{}").get("mode")
            state["created_at"] = row["created_at"]
            state["updated_at"] = row["updated_at"]
            state["error"] = row["error"]
        if task_dir.exists():
            state.update(_artefact_state(task_dir))
        return state

    def list_tasks(self, limit: int = 200) -> list[Dict[str, Any]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?",
                (limit,)).fetchall()
        out = []
        for row in rows:
            session = json.loads(row["session_config"] or "{}")
            extra = _artefact_state(self.tasks_dir / row["task_id"])
            entry = {
                "task_id": row["task_id"], "status": row["status"],
                "mode": session.get("mode") or extra.get("mode") or "—",
                "created_at": row["created_at"], "updated_at": row["updated_at"],
                "started_at": row["created_at"],
                "finished_at": (extra.get("last_event_at")
                                or extra.get("finished_at")
                                or row["updated_at"]),
                "description": (row["description"] or "")[:200],
                "restart_count": int(row["restart_count"] or 0),
                # Why it stopped (Part 373): the queue writes this when a run
                # is cancelled, fails or is blocked, and the list had no way to
                # say so. None for a run that ended on its own.
                "error": row["error"],
            }
            if "cost_usd" in extra:
                entry["cost_usd"] = extra["cost_usd"]
            if "tokens" in extra:
                tokens = extra["tokens"]
                entry["tokens"] = dict(tokens,
                                       total=int(tokens.get("input", 0))
                                       + int(tokens.get("output", 0)))
            if "has_result" in extra:
                entry["has_result"] = extra["has_result"]
            if "graph_metrics" in extra:
                entry["graph_metrics"] = extra["graph_metrics"]
            if "progress" in extra:
                entry["progress"] = extra["progress"]
            try:
                began = timeutil.parse(row["created_at"])
                ended = timeutil.parse(entry["finished_at"])
                entry["duration_ms"] = max(0, int((ended - began).total_seconds() * 1000))
            except ValueError:
                pass
            out.append(entry)
        return out

    def kill_task(self, task_id: str) -> bool:
        """Cancel a run: mark it, and ask the worker to stop at its next boundary.

        The marker file is what the orchestrator checks between stages. Writing
        it before the row is updated means a run that starts in the same
        millisecond still sees the request.
        """
        with self._lock:
            row = self._db.execute("SELECT status FROM tasks WHERE task_id=?",
                                   (task_id,)).fetchone()
        if row is None:
            return False
        self._cancelled.add(task_id)
        self._request_cancel(task_id)
        if row["status"] in ("queued", "running"):
            # The reason is written with the status (Part 373): a row that says
            # only `cancelled` cannot tell the operator whether a stage ran.
            # A queued run never starts; a running one is asked to stop at its
            # next boundary and keeps what it wrote. When the worker reaches
            # that boundary it rewrites this with the node it stopped after.
            reason = ("cancelled before it started; no stage ran"
                      if row["status"] == "queued" else
                      ("cancelled by the operator; the stage in flight keeps its files"
                       if self._stages_started(task_id) else
                       # A run is `running` from the moment a worker picks it up,
                       # which is before its first stage reports a node. Measured
                       # live: a run stopped 2 s after queueing answered `was:
                       # running` and had written nothing but `run_queued`, so the
                       # "stage in flight" sentence claimed a stage that never
                       # began. Three states, three sentences.
                       "cancelled by the operator before the first stage began; nothing ran"))
            with self._lock:
                self._db.execute(
                    "UPDATE tasks SET status='cancelled', updated_at=?, error=? "
                    "WHERE task_id=?",
                    (timeutil.iso(), reason, task_id))
                self._db.commit()
        return True

    def _stages_started(self, task_id: str) -> bool:
        """Did any stage report a node yet?

        `running` is set when a worker picks the row up; the first stage reports
        its node a moment later. Cancelling in that window has to say so, and the
        only honest source is the run's own event ledger.
        """
        path = self.tasks_dir / task_id / "events.jsonl"
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            return False
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                payload = json.loads(line)
            except ValueError:
                continue
            if payload.get("node"):
                return True
        return False

    def _request_cancel(self, task_id: str) -> None:
        directory = self.tasks_dir / task_id
        try:
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "cancel.requested").write_text(
                timeutil.iso() + "\n", encoding="utf-8")
        except OSError:
            # An unwritable task directory still gets the in-memory flag, which
            # a worker in this process honours before its first stage.
            pass

    def recover(self) -> int:
        """Mark tasks left running by a previous process as interrupted.

        The reason is recorded with the status (Part 373) for the same reason a
        cancellation records one: `interrupted` on its own says nothing about
        whether a stage ran, and the list draws this sentence under the outcome
        word. A run the process was inside keeps whatever it wrote to disk; this
        is a note, not a cleanup.
        """
        reason = "interrupted: the process running this stopped before it finished"
        with self._lock:
            cursor = self._db.execute(
                "UPDATE tasks SET status='interrupted', updated_at=?, error=? "
                "WHERE status IN ('queued','running')", (timeutil.iso(), reason))
            self._db.commit()
            return cursor.rowcount

    def recover_and_restart(self, max_restarts: int = 3) -> Dict[str, int]:
        """Requeue interrupted rows for a new process, bounded by restart count.

        A row left queued/running when the previous process died is not a
        completed run: re-submitting its stored description/session config lets
        the engine resume from its mode handoff. Rows that already used the
        restart budget are settled as interrupted instead of looping forever.
        """
        requeued: list[Dict[str, Any]] = []
        exhausted = 0
        with self._lock:
            rows = self._db.execute(
                "SELECT task_id, description, session_config, status, restart_count "
                "FROM tasks WHERE status IN ('queued','running')").fetchall()
            for row in rows:
                count = int(row["restart_count"] or 0)
                if count >= int(max_restarts):
                    self._db.execute(
                        "UPDATE tasks SET status='interrupted', updated_at=?, error=? "
                        "WHERE task_id=?",
                        (timeutil.iso(),
                         "interrupted: auto-restart limit reached after %d attempt(s)"
                         % count, row["task_id"]))
                    exhausted += 1
                    continue
                try:
                    session = json.loads(row["session_config"] or "{}")
                except ValueError:
                    session = {}
                if not isinstance(session, dict):
                    session = {}
                if str(row["status"]) == "running":
                    session["resume_from_handoff"] = True
                self._db.execute(
                    "UPDATE tasks SET status='queued', updated_at=?, error=?, "
                    "session_config=?, restart_count=? WHERE task_id=?",
                    (timeutil.iso(), None,
                     json.dumps(session, sort_keys=True), count + 1,
                     row["task_id"]))
                requeued.append({"task_id": str(row["task_id"]),
                                 "description": str(row["description"]),
                                 "session_config": session,
                                 "restart_count": count + 1})
            self._db.commit()
        for row in requeued:
            self._executor.submit(self._run, row["task_id"],
                                  row["description"], row["session_config"])
        return {"requeued": len(requeued), "exhausted": exhausted}

    def close(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)
        with self._lock:
            self._db.close()


class QueueFull(RuntimeError):
    status_code = 429


def topological_nodes(nodes: Dict[str, Any]) -> list[tuple[str, Any]]:
    """Dependency order for an ExecuGraph node map.

    The JSON object preserves insertion order, but a graph read after a merge
    need not; sorting alphabetically puts FINAL_OUTPUT first and START last,
    which reads as if the run ran backwards. Dependencies are authoritative.
    """
    ordered: list[str] = []
    seen: set[str] = set()

    def visit(name: str, stack: set[str]) -> None:
        if name in seen or name in stack:
            return
        node = nodes.get(name) or {}
        deps = node.get("dependencies") if isinstance(node, dict) else []
        for dep in deps or []:
            if dep in nodes:
                visit(str(dep), stack | {name})
        seen.add(name)
        ordered.append(name)

    for name in nodes:
        visit(str(name), set())
    for name in nodes:
        if name not in seen:
            ordered.append(str(name))
    # A final-output sink is a leaf with no descendants; keep it after the
    # rounds even when the JSON object happened to be written sink-first.
    ordered.sort(key=lambda name: 1 if ("FINAL" in name.upper()
                                        or "OUTPUT" in name.upper()) else 0)
    return [(name, nodes[name]) for name in ordered]


def _artefact_state(task_dir: Path) -> Dict[str, Any]:
    """Derive progress and cost from files; missing files stay absent."""
    out: Dict[str, Any] = {}
    events = task_dir / "events.jsonl"
    if events.exists():
        try:
            for line in events.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                payload = json.loads(line)
                if payload.get("type") == "run_started" and payload.get("mode"):
                    out["mode"] = payload["mode"]
                stamp = payload.get("ts") or payload.get("at")
                if stamp:
                    out["last_event_at"] = stamp
        except (OSError, ValueError):
            pass
    graph = task_dir / "execugraph.json"
    if graph.exists():
        try:
            payload = json.loads(graph.read_text(encoding="utf-8"))
            nodes = payload.get("nodes", {})
            if isinstance(nodes, dict):
                out["progress"] = [
                    {"node": node_id,
                     "status": node.get("status") if isinstance(node, dict) else None}
                    for node_id, node in topological_nodes(nodes)
                ]
                out["graph_metrics"] = payload.get("metrics", {})
        except (OSError, ValueError):
            out["progress_error"] = "execugraph unreadable"
    cost = task_dir / "cost.json"
    if cost.exists():
        try:
            payload = json.loads(cost.read_text(encoding="utf-8"))
            out["cost_usd"] = payload.get("cost_usd", 0.0)
            out["tokens"] = {"input": payload.get("input_tokens", 0),
                             "output": payload.get("output_tokens", 0)}
            if payload.get("updated_at"):
                out["finished_at"] = payload["updated_at"]
        except (OSError, ValueError):
            out["cost_error"] = "cost unreadable"
    final_candidates = (
        task_dir / "final" / "stage_output.md",
        task_dir / "final" / "verified_result.md",
        task_dir / "final" / "pattern_result.md",
    )
    if any(path.exists() for path in final_candidates):
        out["has_result"] = True
    result = task_dir / "result.json"
    if result.exists():
        try:
            payload = json.loads(result.read_text(encoding="utf-8"))
            if isinstance(payload, dict):
                if payload.get("mode") and not out.get("mode"):
                    out["mode"] = payload["mode"]
                if payload.get("final_output") and Path(str(payload["final_output"])).is_file():
                    out["has_result"] = True
        except (OSError, ValueError):
            pass
    return out