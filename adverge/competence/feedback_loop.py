"""Feedback loop (Part 39).

Records an outcome and the action it implies, then requires the next round to
show the action was applied. A loop that never closes is reported as open.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class FeedbackLoop:
    rounds: List[Dict[str, Any]] = field(default_factory=list)

    def record(self, *, outcome: str, action: str) -> Dict[str, Any]:
        if not outcome.strip() or not action.strip():
            raise ValueError("outcome and action are required")
        row = {"round": len(self.rounds) + 1, "outcome": outcome,
               "action": action, "applied": False}
        self.rounds.append(row)
        return row

    def applied(self, round_index: int) -> Dict[str, Any]:
        for row in self.rounds:
            if row["round"] == round_index:
                row["applied"] = True
                return row
        raise KeyError("unknown round: %s" % round_index)

    def open_actions(self) -> List[Dict[str, Any]]:
        return [row for row in self.rounds if not row["applied"]]

    def summary(self) -> Dict[str, Any]:
        return {"rounds": len(self.rounds),
                "open": len(self.open_actions()),
                "closed": len(self.rounds) - len(self.open_actions())}
