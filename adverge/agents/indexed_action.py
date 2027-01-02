"""Indexed actions (Part 31).

An action carries a monotonic index so replay order is unambiguous. A duplicate
index is refused.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class Action:
    index: int
    actor: str
    action: str


class ActionLog:
    def __init__(self) -> None:
        self._rows: List[Action] = []
        self._next = 1

    def add(self, actor: str, action: str) -> Action:
        if not actor.strip() or not action.strip():
            raise ValueError("actor and action are required")
        row = Action(self._next, actor, action)
        self._rows.append(row)
        self._next += 1
        return row

    def replay(self) -> List[Dict[str, Any]]:
        return [{"index": row.index, "actor": row.actor, "action": row.action}
                for row in self._rows]
