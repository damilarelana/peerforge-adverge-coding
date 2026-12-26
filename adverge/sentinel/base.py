"""Detector base (Part 325).

A detector is a pure observer: it receives an observation and returns signals.
It may not mutate the run, and an exception inside a detector is caught by the
monitor — a broken detector must not take the pipeline with it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Observation:
    text: str
    phase: str = ""
    goal: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {"text": self.text, "phase": self.phase, "goal": self.goal,
                "metadata": dict(self.metadata)}


class Detector:
    name = "detector"

    def observe(self, observation: Observation) -> List[Dict[str, Any]]:
        raise NotImplementedError

    def healthy(self) -> bool:
        return True


class FunctionDetector(Detector):
    """Adapter for a plain function ``f(observation) -> signals``."""

    def __init__(self, name: str, function, *, enabled: bool = True):
        if not callable(function):
            raise TypeError("detector function must be callable")
        self.name = name
        self._function = function
        self.enabled = enabled

    def observe(self, observation: Observation) -> List[Dict[str, Any]]:
        if not self.enabled:
            return []
        return list(self._function(observation) or [])

    def healthy(self) -> bool:
        return self.enabled