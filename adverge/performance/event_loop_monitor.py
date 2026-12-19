"""Event-loop lag monitor (Part 215).

A synchronous engine still has a latency budget: if a tick arrives later than
expected, something blocked. The monitor keeps a bounded window, reports the
worst lag, and raises an alert only after consecutive breaches — one slow tick
is noise, three are a stall.
"""
from __future__ import annotations

import time
from collections import deque
from typing import Any, Deque, Dict, Iterable, Optional


class LoopMonitor:
    def __init__(self, expected_interval_ms: float = 50.0,
                 *, threshold_ms: float = 200.0, window: int = 120,
                 consecutive: int = 3, clock=time.monotonic):
        if expected_interval_ms <= 0:
            raise ValueError("expected_interval_ms must be positive")
        self.expected = float(expected_interval_ms)
        self.threshold = float(threshold_ms)
        self.consecutive = max(1, int(consecutive))
        self._clock = clock
        self._last: Optional[float] = None
        self._window: Deque[float] = deque(maxlen=max(1, window))
        self._breaches = 0
        self.alerts = 0

    def tick(self, *, now: Optional[float] = None) -> Dict[str, Any]:
        current = float(now if now is not None else self._clock()) * 1000.0
        if self._last is None:
            self._last = current
            return {"lag_ms": 0.0, "alert": False, "breaches": 0}
        lag = max(0.0, current - self._last - self.expected)
        self._last = current
        self._window.append(round(lag, 3))
        if lag >= self.threshold:
            self._breaches += 1
        else:
            self._breaches = 0
        alert = self._breaches >= self.consecutive
        if alert:
            self.alerts += 1
            self._breaches = 0
        return {"lag_ms": round(lag, 3), "alert": alert,
                "breaches": self._breaches, "alerts": self.alerts}

    def stats(self) -> Dict[str, Any]:
        if not self._window:
            return {"samples": 0, "max_lag_ms": 0.0, "avg_lag_ms": 0.0,
                    "alerts": self.alerts}
        rows = list(self._window)
        return {"samples": len(rows), "max_lag_ms": max(rows),
                "avg_lag_ms": round(sum(rows) / len(rows), 3),
                "alerts": self.alerts}


def trailing(rows: Iterable[float], limit: int = 120) -> list[float]:
    return list(rows)[-limit:]