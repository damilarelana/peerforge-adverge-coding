"""Background-work jitter budget (Part 215).

Background work is allowed to be late; it is not allowed to bunch. The budget
permits at most N runs per window, spaced by a deterministic jitter derived from
the schedule index, so a hundred agents do not wake on the same millisecond.
"""
from __future__ import annotations

import hashlib
from collections import deque
from typing import Any, Deque, Dict, Optional


def deterministic_jitter(seed: str, *, span_ms: int = 1000) -> int:
    """Stable jitter in [0, span_ms) derived from the seed."""
    if span_ms <= 0:
        raise ValueError("span_ms must be positive")
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") % span_ms


class JitterBudget:
    def __init__(self, *, max_per_window: int = 4, window_seconds: float = 1.0):
        if max_per_window < 1:
            raise ValueError("max_per_window must be >= 1")
        if window_seconds <= 0:
            raise ValueError("window_seconds must be positive")
        self.max_per_window = max_per_window
        self.window = float(window_seconds)
        self._runs: Deque[float] = deque()
        self._deferred = 0
        self._admitted = 0

    def allow(self, now: float, *, seed: str = "") -> Dict[str, Any]:
        current = float(now)
        while self._runs and current - self._runs[0] >= self.window:
            self._runs.popleft()
        if len(self._runs) >= self.max_per_window:
            self._deferred += 1
            return {"allowed": False, "wait_ms": int(self.window * 1000),
                    "jitter_ms": deterministic_jitter(seed or str(current))}
        self._runs.append(current)
        self._admitted += 1
        return {"allowed": True, "wait_ms": 0,
                "jitter_ms": deterministic_jitter(seed or str(current))}

    def stats(self) -> Dict[str, int]:
        return {"admitted": self._admitted, "deferred": self._deferred,
                "in_window": len(self._runs)}