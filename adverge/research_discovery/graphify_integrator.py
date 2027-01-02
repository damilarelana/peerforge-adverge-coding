"""Research graph integration (Part 60, Part 227).

Adds discovery records to a citation graph and reports nodes without any edge.
An isolated node is listed; it is not silently dropped.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Set


def integrate(records: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    nodes: Set[str] = set()
    edges: List[List[str]] = []
    for record in records:
        ident = str(record.get("id", "")).strip()
        if not ident:
            continue
        nodes.add(ident)
        for target in record.get("cites", []) or []:
            target = str(target)
            nodes.add(target)
            edges.append([ident, target])
    linked = {end for edge in edges for end in edge}
    return {"nodes": len(nodes), "edges": len(edges),
            "isolated": sorted(nodes - linked), "graph": {"nodes": sorted(nodes),
                                                          "edges": edges}}
