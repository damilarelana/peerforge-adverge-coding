"""Swarm tree generation (Part 133).

Builds a balanced assignment tree from a root and a list of members. The tree is
deterministic: members are sorted before assignment.
"""
from __future__ import annotations

from typing import Any, Dict, List


def build(root: str, members: List[str], *, fan_out: int = 2) -> Dict[str, Any]:
    if not root.strip():
        raise ValueError("root is required")
    if fan_out < 1:
        raise ValueError("fan_out must be >= 1")
    rows = sorted({member for member in members if member.strip()})
    tree: Dict[str, List[str]] = {root: []}
    frontier = [root]
    index = 0
    while index < len(rows):
        parents = frontier
        frontier = []
        for parent in parents:
            for _ in range(fan_out):
                if index >= len(rows):
                    break
                child = rows[index]
                index += 1
                tree[parent].append(child)
                tree[child] = []
                frontier.append(child)
        if not frontier:
            break
    return {"root": root, "tree": tree, "assigned": index,
            "complete": index == len(rows)}
