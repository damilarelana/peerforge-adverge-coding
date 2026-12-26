"""Exploration planner (Part 60, Part 12.41).

Turns a set of unknowns into an ordered probe plan under a budget: each probe
names the unknown it reduces and its cost. Once the budget is spent, remaining
unknowns are reported as unexplored, not dropped.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List


@dataclass(frozen=True)
class Unknown:
    id: str
    question: str
    cost: float = 1.0
    impact: float = 1.0

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.question.strip():
            raise ValueError("an unknown needs an id and a question")
        if self.cost <= 0:
            raise ValueError("cost must be positive")


def plan(unknowns: Iterable[Unknown], *, budget: float = 5.0) -> Dict[str, Any]:
    if budget <= 0:
        raise ValueError("budget must be positive")
    ranked = sorted(unknowns, key=lambda row: (-(row.impact / row.cost), row.id))
    chosen: List[Dict[str, Any]] = []
    spent = 0.0
    skipped: List[Dict[str, Any]] = []
    for unknown in ranked:
        if spent + unknown.cost <= budget:
            chosen.append({"id": unknown.id, "question": unknown.question,
                           "cost": unknown.cost})
            spent = round(spent + unknown.cost, 4)
        else:
            skipped.append({"id": unknown.id, "reason": "budget exhausted"})
    return {"probes": chosen, "skipped": skipped, "spent": spent,
            "budget": budget, "complete": not skipped}
