"""Bounded queue (Part 122).

A FIFO queue with a hard capacity. A push beyond capacity is refused, not
silently dropped.
"""
from __future__ import annotations

from typing import Any, Dict, List


class BoundedQueue:
    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        self.capacity = capacity
        self._rows: List[Any] = []

    def push(self, item: Any) -> Dict[str, Any]:
        if len(self._rows) >= self.capacity:
            return {"ok": False, "reason": "queue full", "size": len(self._rows)}
        self._rows.append(item)
        return {"ok": True, "size": len(self._rows)}

    def pop(self) -> Any:
        return self._rows.pop(0) if self._rows else None

    def size(self) -> int:
        return len(self._rows)
