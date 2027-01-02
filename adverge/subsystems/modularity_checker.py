"""Modularity checker (Part 132).

Builds the internal import graph and reports cycles and coupling. A cycle is a
hard finding; coupling is reported as numbers (afferent, efferent, instability)
without a pass/fail opinion.
"""
from __future__ import annotations

import ast
from typing import Any, Dict, Iterable, List, Mapping, Optional, Set

MODULE_PREFIX = "adverge"


def _keys(module: str, names: Iterable[str]) -> Set[str]:
    """Module path candidates: adverge.b -> adverge/b.py, adverge/b/__init__.py."""
    base = module.replace(".", "/")
    keys = {base + ".py", base + "/__init__.py"}
    for name in names:
        child = base + "/" + name
        keys |= {child + ".py", child + "/__init__.py"}
    return keys


def _imports(tree: ast.AST) -> Set[str]:
    found: Set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            if node.module.startswith(MODULE_PREFIX):
                found |= _keys(node.module, [alias.name for alias in node.names])
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith(MODULE_PREFIX):
                    found |= _keys(alias.name, [])
    return found


def build_graph(sources: Mapping[str, str]) -> Dict[str, List[str]]:
    graph: Dict[str, List[str]] = {}
    for module, source in sources.items():
        try:
            tree = ast.parse(source)
        except SyntaxError:
            graph[module] = []
            continue
        graph[module] = sorted(name for name in _imports(tree)
                               if name in sources)
    return graph


def cycles(graph: Mapping[str, Iterable[str]]) -> List[List[str]]:
    found: List[List[str]] = []
    state: Dict[str, int] = {}
    stack: List[str] = []

    def visit(node: str) -> None:
        state[node] = 1
        stack.append(node)
        for neighbour in graph.get(node, ()):
            if state.get(neighbour, 0) == 0:
                visit(neighbour)
            elif state.get(neighbour) == 1:
                start = stack.index(neighbour)
                cycle = stack[start:] + [neighbour]
                canonical = min(cycle[:-1])
                if not any(min(row[:-1]) == canonical and len(row) == len(cycle)
                           for row in found):
                    found.append(cycle)
        stack.pop()
        state[node] = 2

    for node in sorted(graph):
        if state.get(node, 0) == 0:
            visit(node)
    return found


def coupling(graph: Mapping[str, Iterable[str]]) -> Dict[str, Dict[str, Any]]:
    afferent: Dict[str, int] = {node: 0 for node in graph}
    for node, neighbours in graph.items():
        for neighbour in set(neighbours):
            afferent[neighbour] = afferent.get(neighbour, 0) + 1
    rows = {}
    for node, neighbours in graph.items():
        efferent = len(set(neighbours))
        total = efferent + afferent.get(node, 0)
        rows[node] = {"afferent": afferent.get(node, 0), "efferent": efferent,
                      "instability": round(efferent / total, 4) if total else 0.0}
    return rows


def report(sources: Mapping[str, str]) -> Dict[str, Any]:
    graph = build_graph(sources)
    found = cycles(graph)
    return {"modules": len(graph), "edges": sum(len(v) for v in graph.values()),
            "cycles": found, "cycle_count": len(found),
            "coupling": coupling(graph), "ok": not found}
