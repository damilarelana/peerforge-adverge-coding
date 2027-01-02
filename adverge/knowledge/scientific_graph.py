"""Scientific claim graph (Part 43).

Claims are nodes, support relations are edges. A claim with no supporting
evidence is listed as unsupported; a cycle in support is reported.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping, Set


def build(claims: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    nodes: Set[str] = set()
    edges = []
    for claim in claims:
        ident = str(claim.get("id", "")).strip()
        if not ident:
            continue
        nodes.add(ident)
        for support in claim.get("supports", []) or []:
            nodes.add(str(support))
            edges.append((ident, str(support)))
    supported = {target for _, target in edges}
    return {"nodes": len(nodes), "edges": len(edges),
            "unsupported": sorted(nodes - supported),
            "cyclic": _has_cycle(nodes, edges)}


def _has_cycle(nodes: Set[str], edges: list) -> bool:
    adjacency: Dict[str, list] = {node: [] for node in nodes}
    for source, target in edges:
        adjacency[source].append(target)
    state: Dict[str, int] = {}

    def visit(node: str) -> bool:
        state[node] = 1
        for neighbour in adjacency.get(node, ()):
            if state.get(neighbour, 0) == 0:
                if visit(neighbour):
                    return True
            elif state.get(neighbour) == 1:
                return True
        state[node] = 2
        return False

    return any(visit(node) for node in nodes if state.get(node, 0) == 0)
