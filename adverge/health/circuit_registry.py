"""Circuit registry (Part 33).

Tracks circuit state per dependency: closed, open, half-open. Transitions are
explicit; an illegal transition is refused.
"""
from __future__ import annotations

from typing import Any, Dict

EDGES = {"closed": {"open"}, "open": {"half-open"}, "half-open": {"closed", "open"}}


class CircuitRegistry:
    def __init__(self) -> None:
        self._states: Dict[str, str] = {}

    def register(self, name: str) -> str:
        if not name.strip():
            raise ValueError("name is required")
        self._states.setdefault(name, "closed")
        return self._states[name]

    def move(self, name: str, target: str) -> str:
        current = self._states.get(name)
        if current is None:
            raise KeyError("unknown circuit: %s" % name)
        if target not in EDGES[current]:
            raise ValueError("illegal transition %s -> %s" % (current, target))
        self._states[name] = target
        return target

    def snapshot(self) -> Dict[str, str]:
        return dict(sorted(self._states.items()))
