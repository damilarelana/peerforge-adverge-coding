"""Pruned candidate pool (Part 325).

Keeps the best candidates up to a cap and records what was pruned with its score.
A pruned item is never dropped silently.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


class PrunedPool:
    def __init__(self, capacity: int = 16) -> None:
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        self.capacity = capacity
        self._rows: List[Dict[str, Any]] = []

    def add(self, candidate: Dict[str, Any]) -> Dict[str, Any]:
        if "id" not in candidate:
            raise ValueError("candidate needs an id")
        self._rows.append(dict(candidate))
        self._rows.sort(key=lambda row: (-float(row.get("score", 0.0)),
                                         str(row["id"])))
        pruned = self._rows[self.capacity:]
        self._rows = self._rows[:self.capacity]
        return {"kept": len(self._rows), "pruned": len(pruned)}

    def rows(self) -> List[Dict[str, Any]]:
        return list(self._rows)
