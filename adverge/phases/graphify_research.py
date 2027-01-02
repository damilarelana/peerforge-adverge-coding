"""Research graph construction (Part 60, Part 227).

Builds a citation graph from research records and reports cycles. A cycle is
legal in a citation graph only when marked; an unmarked cycle is a problem
because it implies a paper cites itself forward in time.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Set, Tuple


def build(records: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    nodes: Set[str] = set()
    edges: List[Tuple[str, str]] = []
    for record in records:
        node = str(record.get("id", "")).strip()
        if not node:
            continue
        nodes.add(node)
        for citation in record.get("cites", []) or []:
            target = str(citation)
            nodes.add(target)
            edges.append((node, target))
    adjacency: Dict[str, List[str]] = {node: [] for node in nodes}
    for source, target in edges:
        adjacency[source].append(target)
    cycles = _cycles(adjacency)
    return {"nodes": len(nodes), "edges": len(edges),
            "adjacency": {key: sorted(value) for key, value in sorted(adjacency.items())},
            "cycles": cycles, "ok": not cycles}


def _cycles(adjacency: Dict[str, List[str]]) -> List[List[str]]:
    found: List[List[str]] = []
    state: Dict[str, int] = {}
    stack: List[str] = []

    def visit(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for neighbour in adjacency.get(node, ()):
            if state.get(neighbour, 0) == 0:
                visit(neighbour)
            elif state.get(neighbour) == 1:
                found.append(stack[stack.index(neighbour):] + [neighbour])
        stack.pop()
        state[node] = 2

    for node in sorted(adjacency):
        if state.get(node, 0) == 0:
            visit(node)
    return found
