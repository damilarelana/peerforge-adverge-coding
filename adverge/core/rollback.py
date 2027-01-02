"""Rollback plans (Part 72).

Every forward step that changes state names its inverse. The plan validates that
each step has an inverse and that the inverse order is the reverse; a step
without one is rejected before execution starts.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass(frozen=True)
class Step:
    id: str
    inverse: str

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.inverse.strip():
            raise ValueError("a step needs an id and an inverse")


def plan(steps: List[Step]) -> Dict[str, Any]:
    problems = [{"step": step.id, "problem": "inverse equals the step"}
                for step in steps if step.inverse == step.id]
    return {"steps": [step.id for step in steps],
            "rollback_order": [step.inverse for step in reversed(steps)],
            "problems": problems, "ok": bool(steps) and not problems}
