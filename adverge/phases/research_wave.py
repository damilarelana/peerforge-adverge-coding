"""Research waves (Part 60).

Groups research tasks into dependency-ordered waves with a bounded width, so a
batch never starts before its inputs exist. A task whose dependency is not
scheduled is reported; the plan does not silently drop it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional


@dataclass
class Task:
    id: str
    depends_on: List[str] = field(default_factory=list)
    cost: float = 1.0

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("task id is required")
        if self.cost <= 0:
            raise ValueError("cost must be positive")


def plan(tasks: List[Task], *, width: int = 3) -> Dict[str, Any]:
    if width < 1:
        raise ValueError("width must be >= 1")
    by_id = {task.id: task for task in tasks}
    problems = [{"task": task.id, "problem": "unknown dependency %r" % dependency}
                for task in tasks for dependency in task.depends_on
                if dependency not in by_id]
    done: set = set()
    waves: List[List[str]] = []
    remaining = [task for task in tasks if all(
        dependency in by_id for dependency in task.depends_on)]
    while remaining:
        ready = [task.id for task in remaining
                 if all(dependency in done for dependency in task.depends_on)]
        if not ready:
            problems.append({"task": "cycle", "problem": "dependency cycle"})
            break
        wave = ready[:width]
        waves.append(wave)
        done.update(wave)
        remaining = [task for task in remaining if task.id not in done]
    return {"waves": waves, "problems": problems, "tasks": len(tasks),
            "scheduled": len(done), "ok": not problems and len(done) == len(tasks)}
