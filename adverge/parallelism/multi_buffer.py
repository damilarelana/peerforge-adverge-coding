"""Multi-buffer rotation (Part 122).

Rotates writes across buffers and reports each buffer's fill. Overwriting the
active buffer is refused while it is being read.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class MultiBuffer:
    size: int = 2
    _buffers: List[List[Any]] = field(default_factory=list)
    _active: int = 0

    def __post_init__(self) -> None:
        if self.size < 1:
            raise ValueError("size must be >= 1")
        self._buffers = [[] for _ in range(self.size)]

    def write(self, value: Any) -> Dict[str, Any]:
        buffer = self._buffers[self._active]
        if buffer:
            return {"ok": False, "reason": "active buffer not drained"}
        buffer.append(value)
        return {"ok": True, "buffer": self._active}

    def drain(self) -> List[Any]:
        rows = self._buffers[self._active]
        self._buffers[self._active] = []
        self._active = (self._active + 1) % self.size
        return rows

    def fill(self) -> List[int]:
        return [len(buffer) for buffer in self._buffers]
