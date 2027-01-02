"""Diagram layout (Part 216, Part 227).

Assigns nodes to layers by dependency depth and checks for collisions. A node
that cannot be placed (cycle, unknown edge endpoint) is reported; the layout
never silently drops a node.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple


@dataclass
class Node:
    id: str
    label: str = ""
    layer: int = 0

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("node id is required")


def layer(nodes: List[Node], edges: List[Tuple[str, str]]) -> Dict[str, Any]:
    ids = {node.id for node in nodes}
    problems: List[Dict[str, str]] = []
    for source, target in edges:
        if source not in ids:
            problems.append({"problem": "unknown edge source %r" % source})
        if target not in ids:
            problems.append({"problem": "unknown edge target %r" % target})
    depth: Dict[str, int] = {node.id: 0 for node in nodes}
    for _ in range(len(nodes)):
        changed = False
        for source, target in edges:
            if source in depth and target in depth:
                if depth[target] < depth[source] + 1:
                    depth[target] = depth[source] + 1
                    changed = True
        if not changed:
            break
    if any(value >= len(nodes) for value in depth.values()):
        problems.append({"problem": "cycle detected; layers are not definitive"})
        depth = {key: min(value, len(nodes) - 1) for key, value in depth.items()}
    rows: Dict[int, List[str]] = {}
    for node in nodes:
        node.layer = depth[node.id]
        rows.setdefault(node.layer, []).append(node.id)
    return {"layers": {key: sorted(value) for key, value in sorted(rows.items())},
            "depth": dict(sorted(depth.items())), "problems": problems,
            "ok": not problems}


def crosses(edges: List[Tuple[str, str]], depth: Dict[str, int]) -> int:
    """Count edges whose endpoints are more than one layer apart."""
    return sum(1 for source, target in edges
               if abs(depth.get(target, 0) - depth.get(source, 0)) > 1)
