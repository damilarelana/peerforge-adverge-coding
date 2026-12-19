"""Read-only API facade (Part 321, Part 13).

The facade is the composition point: repository queries, task state, and ledger
summaries, each bounded. It exposes no mutation; a caller that needs to act goes
through the orchestrator or the service, not through this object.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from adverge.api.repo_query import RepoQuery
from adverge.knowledge.query import LedgerQuery


class Facade:
    def __init__(self, root: Path | str = ".", *,
                 tasks_dir: Path | str = "tasks",
                 ledger_root: Path | str = "ledger"):
        self.root = Path(root)
        self.tasks_dir = Path(tasks_dir)
        self.repo = RepoQuery(root)
        self.ledger = LedgerQuery(Path(ledger_root))

    def info(self) -> Dict[str, Any]:
        files = self.repo.list_files(limit=500)
        tasks = [path.name for path in self.tasks_dir.iterdir()
                 if path.is_dir()] if self.tasks_dir.exists() else []
        return {"service": "peerforge-adverge", "version": "9.10",
                "root": str(self.root), "files": len(files),
                "tasks": sorted(tasks)[:200], "task_count": len(tasks)}

    def task(self, task_id: str) -> Dict[str, Any]:
        task_dir = self.tasks_dir / task_id
        if not task_dir.is_dir():
            return {"task_id": task_id, "observed": False,
                    "error": "task not found"}
        result: Dict[str, Any] = {"task_id": task_id, "observed": True,
                                  "files": sorted(path.name for path in
                                                  task_dir.iterdir()
                                                  if path.is_file())}
        cost = task_dir / "cost.json"
        if cost.exists():
            try:
                result["cost"] = json.loads(cost.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                result["cost"] = None
        result["ledger_entries"] = len(self.ledger.task(task_id))
        return result

    def symbol(self, name: str, *, limit: int = 20) -> Dict[str, Any]:
        return {"symbol": name, "matches": self.repo.find_symbol(name, limit=limit)}

    def grep(self, pattern: str, *, limit: int = 50) -> Dict[str, Any]:
        return {"pattern": pattern, "matches": self.repo.grep(pattern, limit=limit),
                "limit": limit}

    def summary(self) -> Dict[str, Any]:
        try:
            ledger = self.ledger.summary()
        except Exception as exc:
            ledger = {"error": "%s: %s" % (type(exc).__name__, exc)}
        return {"info": self.info(), "ledger": ledger}