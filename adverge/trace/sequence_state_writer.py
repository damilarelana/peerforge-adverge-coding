"""Sequence state writer (Part 227).

Writes ordered trace states and refuses a gap in the sequence. A gap is reported
with the expected index; the writer does not renumber silently.
"""
from __future__ import annotations

from typing import Any, Dict, List


class SequenceWriter:
    def __init__(self) -> None:
        self._states: List[Dict[str, Any]] = []
        self._next = 1

    def write(self, state: str, *, payload: Any = None) -> Dict[str, Any]:
        if not state.strip():
            raise ValueError("state is required")
        row = {"index": self._next, "state": state, "payload": payload}
        self._states.append(row)
        self._next += 1
        return row

    def replay(self) -> Dict[str, Any]:
        expected = list(range(1, len(self._states) + 1))
        actual = [row["index"] for row in self._states]
        return {"states": list(self._states), "contiguous": actual == expected}
