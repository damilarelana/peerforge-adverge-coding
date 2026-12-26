"""Diagram planning (Part 216, Part 227).

Plans a diagram from a component list: picks the layout direction, groups nodes
into sections, and derives edges from declared dependencies. It produces a plan,
not an image; a component with no dependencies is still placed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping


@dataclass
class Component:
    id: str
    label: str = ""
    depends_on: List[str] = field(default_factory=list)
    section: str = "core"


def plan(components: List[Component], *, direction: str = "LR") -> Dict[str, Any]:
    if direction not in ("LR", "TD"):
        raise ValueError("direction must be LR or TD")
    ids = {component.id for component in components}
    problems = []
    for component in components:
        for dependency in component.depends_on:
            if dependency not in ids:
                problems.append({"component": component.id,
                                 "problem": "unknown dependency %r" % dependency})
    sections: Dict[str, List[str]] = {}
    for component in components:
        sections.setdefault(component.section, []).append(component.id)
    edges = [(dependency, component.id) for component in components
             for dependency in component.depends_on if dependency in ids]
    return {"direction": direction,
            "nodes": [{"id": component.id,
                       "label": component.label or component.id}
                      for component in components],
            "sections": {name: sorted(rows) for name, rows in sorted(sections.items())},
            "edges": edges, "problems": problems, "ok": not problems}
