"""Swarm graph (Part 133).

Nodes are agents, edges are task handoffs. The graph refuses duplicate nodes and
reports unknown edge endpoints instead of creating them implicitly.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Set


class SwarmGraph:
    def __init__(self) -> None:
        self._nodes: Set[str] = set()
        self._edges: List[Dict[str, str]] = []

    def add(self, node: str) -> str:
        if not node.strip():
            raise ValueError("node id is required")
        if node in self._nodes:
            raise ValueError("node already present: %s" % node)
        self._nodes.add(node)
        return node

    def edge(self, source: str, target: str) -> Dict[str, Any]:
        problems = []
        if source not in self._nodes:
            problems.append("unknown source %r" % source)
        if target not in self._nodes:
            problems.append("unknown target %r" % target)
        if problems:
            return {"ok": False, "problems": problems}
        row = {"from": source, "to": target}
        if row not in self._edges:
            self._edges.append(row)
        return {"ok": True, "edge": row}

    def as_dict(self) -> Dict[str, Any]:
        return {"nodes": sorted(self._nodes), "edges": list(self._edges),
                "count": len(self._nodes)}
