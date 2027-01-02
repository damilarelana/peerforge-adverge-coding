"""Intervention levels (Part 325).

A score maps to one of five levels. Only ``pause`` and ``stop`` require a human;
``nudge`` and ``redirect`` are in-band corrections. The mapping is fixed here
so a detector cannot invent a stronger intervention than the scale defines.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

LEVELS = ("none", "nudge", "redirect", "pause", "stop")


@dataclass(frozen=True)
class Intervention:
    level: str
    message: str
    requires_human: bool = False
    score: float = 0.0

    def as_dict(self) -> Dict[str, Any]:
        return {"level": self.level, "message": self.message,
                "requires_human": self.requires_human, "score": self.score}


def for_score(score: float) -> Intervention:
    value = float(score)
    if value >= 0.9:
        return Intervention("stop", "Stop the run and preserve the checkpoint.", True, value)
    if value >= 0.75:
        return Intervention("pause", "Pause at the next phase boundary for a human decision.", True, value)
    if value >= 0.55:
        return Intervention("redirect", "Restate the goal and continue on the original task.", False, value)
    if value >= 0.35:
        return Intervention("nudge", "Remind the agent of the current phase contract.", False, value)
    return Intervention("none", "", False, value)


def escalate(current: Intervention, proposed: Intervention) -> Intervention:
    """Keep the stronger of two interventions; ties keep the current one."""
    if LEVELS.index(proposed.level) > LEVELS.index(current.level):
        return proposed
    return current