"""Steering messages (Part 33).

Delivers bounded steering messages with priority; old low-priority messages are
dropped first. A dropped message is counted, not silently lost.
"""
from __future__ import annotations

from typing import Any, Dict, List


class SteerBuffer:
    def __init__(self, capacity: int = 8):
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        self.capacity = capacity
        self._rows: List[Dict[str, Any]] = []
        self.dropped = 0

    def push(self, text: str, *, priority: int = 0) -> Dict[str, Any]:
        if not text.strip():
            raise ValueError("text is required")
        self._rows.append({"text": text, "priority": int(priority)})
        self._rows.sort(key=lambda row: -row["priority"])
        if len(self._rows) > self.capacity:
            self._rows.pop()
            self.dropped += 1
        return {"queued": len(self._rows), "dropped": self.dropped}

    def drain(self) -> List[Dict[str, Any]]:
        rows, self._rows = self._rows, []
        return rows
