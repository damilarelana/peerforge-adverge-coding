"""Trajectory recording (Part 165, Part 325).

A bounded record of what the run did, in order: phase, timestamp, and a compact
note. Dwell time per phase is derived, not stored, so the record stays small.
"""
from __future__ import annotations

from collections import deque
from typing import Any, Deque, Dict, List, Optional

from adverge import timeutil


class Trajectory:
    def __init__(self, *, maxlen: int = 500):
        if maxlen < 1:
            raise ValueError("maxlen must be >= 1")
        self._steps: Deque[Dict[str, Any]] = deque(maxlen=maxlen)

    def record(self, phase: str, note: str = "", **metadata: Any) -> Dict[str, Any]:
        step = {"seq": len(self._steps) + 1, "ts": timeutil.iso(),
                "phase": str(phase), "note": note, "metadata": metadata}
        self._steps.append(step)
        return step

    def steps(self) -> List[Dict[str, Any]]:
        return list(self._steps)

    def phases(self) -> List[str]:
        return [step["phase"] for step in self._steps]

    def last(self) -> Optional[Dict[str, Any]]:
        return self._steps[-1] if self._steps else None

    def summary(self) -> Dict[str, Any]:
        counts: Dict[str, int] = {}
        for step in self._steps:
            counts[step["phase"]] = counts.get(step["phase"], 0) + 1
        return {"steps": len(self._steps),
                "phases": dict(sorted(counts.items())),
                "first": self._steps[0]["ts"] if self._steps else None,
                "last": self._steps[-1]["ts"] if self._steps else None}