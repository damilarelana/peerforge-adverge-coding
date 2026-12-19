"""Research graph (Part 60).

Builds a citation graph and reports leaves and roots. A node with no edges is
isolated and named; it is not silently dropped.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Set


def build(edges: Iterable[tuple]) -> Dict[str, Any]:
    rows = [(str(source), str(target)) for source, target in edges]
    nodes: Set[str] = set()
    for source, target in rows:
        nodes.add(source)
        nodes.add(target)
    sources = {source for source, _ in rows}
    targets = {target for _, target in rows}
    return {"nodes": len(nodes), "edges": len(rows),
            "roots": sorted(sources - targets), "leaves": sorted(targets - sources),
            "isolated": sorted(nodes - sources - targets)}
