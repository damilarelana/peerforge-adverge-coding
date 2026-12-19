"""Mission records (Part 22).

A mission states its goal, acceptance criteria, and what is out of scope. A
mission without acceptance criteria is refused: it could never be judged done.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Mission:
    id: str
    goal: str
    acceptance: List[str] = field(default_factory=list)
    out_of_scope: List[str] = field(default_factory=list)
    constraints: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.goal.strip():
            raise ValueError("id and goal are required")
        if not self.acceptance:
            raise ValueError("a mission needs at least one acceptance criterion")

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "goal": self.goal,
                "acceptance": list(self.acceptance),
                "out_of_scope": list(self.out_of_scope),
                "constraints": list(self.constraints)}

    def judge(self, results: Dict[str, bool]) -> Dict[str, Any]:
        missing = [item for item in self.acceptance if item not in results]
        failed = [item for item in self.acceptance if results.get(item) is False]
        return {"complete": not missing and not failed,
                "missing": missing, "failed": failed}
