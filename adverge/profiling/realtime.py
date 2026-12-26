"""Realtime profiling (Part 122).

Tracks named timers and reports totals. A timer never started cannot be stopped;
the attempt is reported instead of a zero.
"""
from __future__ import annotations

import time
from typing import Any, Dict


class Realtime:
    def __init__(self) -> None:
        self._starts: Dict[str, float] = {}
        self.totals: Dict[str, float] = {}

    def start(self, name: str) -> None:
        if not name.strip():
            raise ValueError("name is required")
        self._starts[name] = time.perf_counter()

    def stop(self, name: str) -> Dict[str, Any]:
        started = self._starts.pop(name, None)
        if started is None:
            return {"ok": False, "reason": "timer not started"}
        elapsed = time.perf_counter() - started
        self.totals[name] = round(self.totals.get(name, 0.0) + elapsed, 6)
        return {"ok": True, "seconds": round(elapsed, 6)}

    def report(self) -> Dict[str, Any]:
        return {"totals": dict(sorted(self.totals.items())),
                "total_seconds": round(sum(self.totals.values()), 6)}
