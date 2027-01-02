"""Stage supervisor (Part 33, Part 215).

Watches a stage's heartbeat and output budget. A stage with no heartbeat beyond
its limit is `stuck`, and one over its output budget is `runaway`; the supervisor
reports which and never declares success for a stage it has not seen finish.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Supervisor:
    heartbeat_limit: float = 60.0
    output_limit: int = 100_000
    _beats: Dict[str, float] = field(default_factory=dict)
    _output: Dict[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.heartbeat_limit <= 0:
            raise ValueError("heartbeat_limit must be positive")

    def beat(self, stage: str, *, now: float, output_bytes: int = 0) -> None:
        if not stage.strip():
            raise ValueError("stage is required")
        self._beats[stage] = float(now)
        self._output[stage] = self._output.get(stage, 0) + max(0, int(output_bytes))

    def inspect(self, stage: str, *, now: float) -> Dict[str, Any]:
        last = self._beats.get(stage)
        if last is None:
            return {"stage": stage, "state": "unknown",
                    "reason": "no heartbeat observed"}
        idle = round(float(now) - last, 4)
        if idle > self.heartbeat_limit:
            return {"stage": stage, "state": "stuck", "idle": idle,
                    "reason": "heartbeat exceeded"}
        if self._output.get(stage, 0) > self.output_limit:
            return {"stage": stage, "state": "runaway",
                    "bytes": self._output[stage],
                    "reason": "output budget exceeded"}
        return {"stage": stage, "state": "running", "idle": idle}

    def summary(self) -> Dict[str, Any]:
        return {"stages": sorted(self._beats),
                "output": dict(sorted(self._output.items()))}
