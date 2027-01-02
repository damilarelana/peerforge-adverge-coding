"""Exhaustion guard (Part 9.2).

Stops a loop when the maximum round count is hit or a no-progress window opens.
The reason is explicit; the loop never ends silently.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class Guard:
    max_rounds: int = 3
    patience: int = 2
    _no_progress: int = 0
    _last: float | None = None

    def __post_init__(self) -> None:
        if self.max_rounds < 1 or self.patience < 1:
            raise ValueError("bounds must be >= 1")

    def observe(self, round_index: int, score: float) -> Dict[str, Any]:
        if self._last is not None and score <= self._last:
            self._no_progress += 1
        else:
            self._no_progress = 0
        self._last = score
        exhausted = round_index >= self.max_rounds or self._no_progress >= self.patience
        return {"stop": exhausted, "round": round_index,
                "no_progress": self._no_progress,
                "reason": "max rounds" if round_index >= self.max_rounds else
                          "no progress" if exhausted else ""}
