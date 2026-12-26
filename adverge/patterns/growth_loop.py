"""Pattern growth loop (Part 49).

Promotes a candidate to a pattern only after it recurs across distinct tasks. One
task cannot grow the catalogue.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Set


@dataclass
class GrowthLoop:
    minimum_tasks: int = 2
    candidates: Dict[str, Set[str]] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.minimum_tasks < 1:
            raise ValueError("minimum_tasks must be >= 1")

    def observe(self, signature: str, task_id: str) -> Dict[str, Any]:
        if not signature.strip() or not task_id.strip():
            raise ValueError("signature and task_id are required")
        tasks = self.candidates.setdefault(signature, set())
        tasks.add(task_id)
        promote = len(tasks) >= self.minimum_tasks
        return {"signature": signature, "tasks": len(tasks), "promote": promote}

    def promoted(self) -> List[str]:
        return sorted(sig for sig, tasks in self.candidates.items()
                      if len(tasks) >= self.minimum_tasks)
