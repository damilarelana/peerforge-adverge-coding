"""Workflow contracts (Part 26, Part 133).

A workflow declares each step's inputs, outputs, and preconditions. This module
validates a plan before it runs: an unknown producer for an input, a duplicated
output, or a missing precondition is an error, not a warning that the executor
discovers halfway through.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Optional


@dataclass
class Step:
    id: str
    consumes: List[str] = field(default_factory=list)
    produces: List[str] = field(default_factory=list)
    requires: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("step id is required")


def validate(steps: List[Step], *, initial: Optional[List[str]] = None) -> Dict[str, Any]:
    problems: List[Dict[str, str]] = []
    seen_ids = set()
    available = set(initial or [])
    producers: Dict[str, str] = {}
    for step in steps:
        if step.id in seen_ids:
            problems.append({"step": step.id, "problem": "duplicate step id"})
        seen_ids.add(step.id)
        for item in step.produces:
            if item in producers:
                problems.append({"step": step.id,
                                 "problem": "output %r already produced by %s"
                                            % (item, producers[item])})
            producers[item] = step.id
    for step in steps:
        for item in step.consumes:
            if item not in producers and item not in available:
                problems.append({"step": step.id,
                                 "problem": "input %r has no producer" % item})
        for item in step.requires:
            if item not in available:
                problems.append({"step": step.id,
                                 "problem": "precondition %r not met" % item})
        available.update(step.produces)
    ordered = order(steps, available=set(initial or []))
    return {"steps": len(steps), "ok": not problems, "problems": problems,
            "order": ordered,
            "cycle": ordered is None}


def order(steps: List[Step], *, available=None) -> Optional[List[str]]:
    """Topological order; None when the graph has a cycle."""
    have = set(available or [])
    remaining = list(steps)
    ordered: List[str] = []
    progress = True
    while remaining and progress:
        progress = False
        for step in list(remaining):
            if all(item in have for item in step.consumes):
                ordered.append(step.id)
                have.update(step.produces)
                remaining.remove(step)
                progress = True
    return ordered if not remaining else None
