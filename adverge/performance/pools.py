"""Bounded object pools (Part 215).

Part 215's rule: LIFO pools starve older objects; FIFO keeps reuse fair and
keeps memory flat under bursts. The pool refuses to grow past ``max_size`` and
never blocks forever: ``acquire`` returns ``None`` when exhausted.
"""
from __future__ import annotations

import threading
from collections import deque
from typing import Any, Callable, Deque, Dict, Optional


class BoundedPool:
    def __init__(self, factory: Callable[[], Any], *, max_size: int = 8,
                 reset: Optional[Callable[[Any], Any]] = None):
        if max_size < 1:
            raise ValueError("max_size must be >= 1")
        self.factory = factory
        self.max_size = max_size
        self.reset = reset
        self._free: Deque[Any] = deque()
        self._lock = threading.Lock()
        self._created = 0
        self._acquired = 0
        self._released = 0
        self._discarded = 0

    def acquire(self) -> Any:
        with self._lock:
            if self._free:
                self._acquired += 1
                return self._free.popleft()
            if self._created < self.max_size:
                self._created += 1
                self._acquired += 1
                return self.factory()
        return None

    def release(self, item: Any) -> bool:
        with self._lock:
            if item is None:
                return False
            if len(self._free) >= self.max_size:
                self._discarded += 1
                return False
            self._free.append(self.reset(item) if self.reset else item)
            self._released += 1
            return True

    def warm(self, count: int) -> int:
        warmed = 0
        for _ in range(min(count, self.max_size)):
            item = self.acquire()
            if item is None:
                break
            self.release(item)
            warmed += 1
        return warmed

    def stats(self) -> Dict[str, int]:
        with self._lock:
            return {"max_size": self.max_size, "created": self._created,
                    "free": len(self._free), "acquired": self._acquired,
                    "released": self._released, "discarded": self._discarded}