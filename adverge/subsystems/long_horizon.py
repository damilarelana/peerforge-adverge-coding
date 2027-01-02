"""Long-horizon budgeting (Part 131, Part 236).

Tracks steps and wall-clock against declared limits and emits a checkpoint when
a threshold is crossed. Exhaustion is a `STOPPED` state that names which limit
fired; it is never an empty success.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

CHECKPOINT_AT = 0.75


@dataclass
class Horizon:
    max_steps: int = 100
    max_seconds: float = 3600.0
    steps: int = 0
    elapsed_seconds: float = 0.0
    checkpoints: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.max_steps < 1:
            raise ValueError("max_steps must be >= 1")
        if self.max_seconds <= 0:
            raise ValueError("max_seconds must be positive")

    def tick(self, seconds: float = 0.0, *, note: str = "") -> Dict[str, Any]:
        if seconds < 0:
            raise ValueError("seconds must be non-negative")
        self.steps += 1
        self.elapsed_seconds = round(self.elapsed_seconds + float(seconds), 4)
        state = self.status()
        if state["checkpoint"]:
            self.checkpoints.append({"step": self.steps,
                                     "elapsed_seconds": self.elapsed_seconds,
                                     "note": note})
        return state

    def status(self) -> Dict[str, Any]:
        step_ratio = self.steps / self.max_steps
        time_ratio = self.elapsed_seconds / self.max_seconds
        limit = None
        if step_ratio >= 1.0:
            limit = "steps"
        elif time_ratio >= 1.0:
            limit = "seconds"
        return {"state": "STOPPED" if limit else "OK", "limit": limit,
                "step_ratio": round(step_ratio, 4),
                "time_ratio": round(time_ratio, 4),
                "checkpoint": (max(step_ratio, time_ratio) >= CHECKPOINT_AT
                               and not limit),
                "steps": self.steps, "elapsed_seconds": self.elapsed_seconds}

    def remaining(self) -> Dict[str, Any]:
        return {"steps": max(0, self.max_steps - self.steps),
                "seconds": round(max(0.0, self.max_seconds - self.elapsed_seconds), 4)}
