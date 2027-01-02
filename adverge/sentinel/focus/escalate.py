"""Focus escalation (Part 165, Part 325).

A single high drift score is a warning; repeated high scores are a pattern. The
escalator requires consecutive breaches before it redirects or pauses, so one
odd message does not interrupt a run.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict

LEVELS = ("none", "nudge", "redirect", "pause")


@dataclass
class FocusEscalation:
    warning_at: float = 0.35
    redirect_at: float = 0.55
    pause_at: float = 0.75
    consecutive: int = 2
    streak: int = 0
    level: str = "none"
    history: list = field(default_factory=list)

    def __post_init__(self) -> None:
        if not 0 < self.warning_at < self.redirect_at < self.pause_at <= 1:
            raise ValueError("thresholds must increase within (0, 1]")
        if self.consecutive < 1:
            raise ValueError("consecutive must be >= 1")

    def update(self, score: float) -> Dict[str, Any]:
        value = max(0.0, min(1.0, float(score)))
        if value >= self.warning_at:
            self.streak += 1
        else:
            self.streak = 0
        if self.streak < self.consecutive:
            self.level = "none"
        elif value >= self.pause_at:
            self.level = "pause"
        elif value >= self.redirect_at:
            self.level = "redirect"
        else:
            self.level = "nudge"
        record = {"score": round(value, 4), "streak": self.streak,
                  "level": self.level}
        self.history.append(record)
        return record

    def reset(self) -> None:
        self.streak = 0
        self.level = "none"

    def as_dict(self) -> Dict[str, Any]:
        return {"level": self.level, "streak": self.streak,
                "thresholds": {"warning": self.warning_at,
                               "redirect": self.redirect_at,
                               "pause": self.pause_at},
                "history": self.history[-20:]}