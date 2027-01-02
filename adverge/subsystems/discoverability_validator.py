"""Discoverability validation (Part 341, Part 347).

Checks that every registered surface is reachable from the root and that no
registered link points at an unregistered surface. A link to a missing surface
is the class of defect that renders a dead control:
discoverability is validated before the UI is served.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Set


@dataclass(frozen=True)
class Route:
    id: str
    links: List[str]

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("route id is required")


def validate(routes: Iterable[Route], *, root: str = "overview") -> Dict[str, Any]:
    table = {route.id: list(route.links) for route in routes}
    problems: List[Dict[str, str]] = []
    if root not in table:
        problems.append({"route": root, "problem": "root is not registered"})
    for route_id, links in sorted(table.items()):
        for target in links:
            if target not in table:
                problems.append({"route": route_id,
                                 "problem": "links to unregistered %r" % target})
    reachable: Set[str] = set()
    frontier = [root] if root in table else []
    while frontier:
        current = frontier.pop()
        if current in reachable:
            continue
        reachable.add(current)
        frontier.extend(target for target in table.get(current, [])
                        if target in table)
    orphans = sorted(set(table) - reachable)
    return {"routes": len(table), "reachable": len(reachable),
            "orphans": orphans, "problems": problems,
            "ok": not problems and not orphans}
