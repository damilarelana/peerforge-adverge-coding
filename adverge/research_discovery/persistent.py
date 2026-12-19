"""Persistent discovery queue (Part 60).

Appends queries with state so a restart resumes instead of repeating. An entry
moves queued -> running -> done/failed; an illegal move is refused.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

STATES = ("queued", "running", "done", "failed")
EDGES = {"queued": {"running", "failed"}, "running": {"done", "failed"},
         "done": set(), "failed": set()}


class DiscoveryQueue:
    def __init__(self, path: Path | str = "ledger/discovery_queue.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._rows: List[Dict[str, Any]] = []
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    try:
                        self._rows.append(json.loads(line))
                    except ValueError:
                        continue

    def add(self, query: str) -> Dict[str, Any]:
        if not query.strip():
            raise ValueError("query is required")
        row = {"id": len(self._rows) + 1, "query": query, "state": "queued"}
        self._rows.append(row)
        self._flush()
        return row

    def move(self, row_id: int, target: str) -> Dict[str, Any]:
        for row in self._rows:
            if row["id"] == row_id:
                if target not in EDGES[row["state"]]:
                    raise ValueError("illegal transition %s -> %s"
                                     % (row["state"], target))
                row["state"] = target
                self._flush()
                return row
        raise KeyError("unknown queue row: %s" % row_id)

    def pending(self) -> List[Dict[str, Any]]:
        return [row for row in self._rows if row["state"] in ("queued", "running")]

    def _flush(self) -> None:
        self.path.write_text("".join(json.dumps(row, sort_keys=True) + "\n"
                                     for row in self._rows), encoding="utf-8")
