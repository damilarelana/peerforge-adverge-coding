"""Non-interruption scheduler (Part 27).

Background work runs only inside a declared quiet window and no more often than
its minimum interval. Outside the window the work is deferred with the time it
may run next — not dropped, and not started anyway.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class Window:
    start_hour: int
    end_hour: int

    def __post_init__(self) -> None:
        if not 0 <= self.start_hour <= 23 or not 0 <= self.end_hour <= 23:
            raise ValueError("hours must be in 0..23")
        if self.start_hour == self.end_hour:
            raise ValueError("a window needs distinct start and end hours")

    def contains(self, hour: int) -> bool:
        if self.start_hour < self.end_hour:
            return self.start_hour <= hour < self.end_hour
        return hour >= self.start_hour or hour < self.end_hour


@dataclass
class Scheduler:
    windows: List[Window] = field(default_factory=list)
    min_interval_seconds: int = 3600
    _last_run: Optional[float] = None

    def __post_init__(self) -> None:
        if self.min_interval_seconds < 0:
            raise ValueError("min_interval_seconds must be non-negative")

    def allowed(self, *, now: Optional[float] = None,
                hour: Optional[int] = None) -> Dict[str, Any]:
        current = float(now if now is not None else time.time())
        clock_hour = int(hour if hour is not None else time.localtime(current).tm_hour)
        if self.windows and not any(window.contains(clock_hour) for window in self.windows):
            return {"allowed": False, "reason": "outside quiet windows",
                    "next": self.next_window_start(clock_hour)}
        if self._last_run is not None and \
                current - self._last_run < self.min_interval_seconds:
            wait = self.min_interval_seconds - (current - self._last_run)
            return {"allowed": False, "reason": "minimum interval",
                    "wait_seconds": round(wait, 3)}
        return {"allowed": True, "reason": "window open"}

    def next_window_start(self, hour: int) -> int:
        if not self.windows:
            return hour
        for offset in range(24):
            candidate = (hour + offset) % 24
            if any(window.contains(candidate) for window in self.windows):
                return candidate
        return hour

    def record_run(self, *, now: Optional[float] = None) -> None:
        self._last_run = float(now if now is not None else time.time())

    def status(self) -> Dict[str, Any]:
        return {"windows": [[w.start_hour, w.end_hour] for w in self.windows],
                "min_interval_seconds": self.min_interval_seconds,
                "last_run": self._last_run}
