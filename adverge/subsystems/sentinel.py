"""Stage sentinel (Part 141, Part 215).

Watches a stage's duration and output growth against limits and reports a
watch state. Exceeding a limit is `stalled` or `runaway`, never a silent
continue.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class Sentinel:
    max_seconds: float = 600.0
    max_output_bytes: int = 2_000_000
    started_at: Optional[float] = None
    output_bytes: int = 0

    def __post_init__(self) -> None:
        if self.max_seconds <= 0:
            raise ValueError("max_seconds must be positive")
        if self.max_output_bytes < 0:
            raise ValueError("max_output_bytes must be non-negative")

    def start(self, now: float) -> None:
        self.started_at = float(now)

    def observe(self, *, now: float, output_bytes: int = 0) -> Dict[str, Any]:
        if self.started_at is None:
            raise ValueError("sentinel has not started")
        if output_bytes < 0:
            raise ValueError("output_bytes must be non-negative")
        self.output_bytes += int(output_bytes)
        elapsed = round(float(now) - self.started_at, 4)
        stalled = elapsed > self.max_seconds
        runaway = self.output_bytes > self.max_output_bytes
        state = "stalled" if stalled else "runaway" if runaway else "ok"
        return {"state": state, "elapsed_seconds": elapsed,
                "output_bytes": self.output_bytes,
                "reason": ("time limit" if stalled else
                           "output limit" if runaway else "")}
