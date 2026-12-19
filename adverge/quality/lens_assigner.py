"""Critique lens assignment (Part 130).

Every critiquer gets a lens, and the lenses are balanced: with five agents and
five lenses, each lens is covered exactly once. The offset rotates assignment
across rounds so the same agent does not always review through the same lens.
"""
from __future__ import annotations

from typing import Dict, Iterable, List

LENSES = ("correctness", "security", "performance", "readability", "generality")


def assign(agents: Iterable[str], *, offset: int = 0) -> Dict[str, str]:
    """Assign a lens to each agent, balanced and deterministic."""
    names = list(agents)
    if not names:
        return {}
    assignment = {}
    for index, agent in enumerate(names):
        assignment[agent] = LENSES[(index + offset) % len(LENSES)]
    return assignment


def coverage(assignment: Dict[str, str]) -> Dict[str, int]:
    counts = {lens: 0 for lens in LENSES}
    for lens in assignment.values():
        counts[lens] = counts.get(lens, 0) + 1
    return counts


def is_balanced(assignment: Dict[str, str]) -> bool:
    if not assignment:
        return True
    counts = list(coverage(assignment).values())
    return max(counts) - min(counts) <= 1


def assignment_rows(assignment: Dict[str, str]) -> List[Dict[str, str]]:
    return [{"agent": agent, "lens": lens}
            for agent, lens in sorted(assignment.items())]