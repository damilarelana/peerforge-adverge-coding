"""Import graph and blast radius (Parts 223, 321).

The graph is derived from the source, not maintained by hand. Imports are
resolved to files where possible; unresolved imports are kept as external nodes
so a missing dependency is visible rather than dropped.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set


@dataclass
class ImportGraph:
    nodes: Set[str] = field(default_factory=set)
    edges: Dict[str, Set[str]] = field(default_factory=dict)
    unresolved: Set[str] = field(default_factory=set)

    def add_node(self, name: str) -> None:
        self.nodes.add(name)
        self.edges.setdefault(name, set())

    def add_edge(self, source: str, target: str) -> None:
        self.add_node(source)
        self.add_node(target)
        self.edges[source].add(target)

    def to_dict(self) -> Dict[str, Any]:
        return {"nodes": sorted(self.nodes),
                "edges": {key: sorted(value) for key, value in sorted(self.edges.items())},
                "unresolved": sorted(self.unresolved)}


def build(root: Path | str, *, limit: int = 2000) -> ImportGraph:
    base = Path(root).resolve()
    files = sorted(path for path in base.rglob("*.py")
                   if path.is_file() and "__pycache__" not in path.parts)[:limit]
    by_module: Dict[str, str] = {}
    for path in files:
        relative = path.relative_to(base).with_suffix("")
        module = ".".join(relative.parts)
        by_module[module] = str(relative)
        if module.endswith(".__init__"):
            by_module[module[:-9]] = str(relative)
    graph = ImportGraph()
    for path in files:
        source = str(path.relative_to(base).with_suffix(""))
        graph.add_node(source)
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            targets: List[str] = []
            if isinstance(node, ast.Import):
                targets = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                targets = [node.module]
                targets += ["%s.%s" % (node.module, alias.name) for alias in node.names]
            for target in targets:
                resolved = _resolve(target, by_module)
                if resolved:
                    graph.add_edge(source, resolved)
                elif "." in target.split(".")[0] or target.split(".")[0] in by_module:
                    graph.unresolved.add(target)
    return graph


def _resolve(target: str, by_module: Dict[str, str]) -> Optional[str]:
    if target in by_module:
        return by_module[target]
    parts = target.split(".")
    for end in range(len(parts), 0, -1):
        candidate = ".".join(parts[:end])
        if candidate in by_module:
            return by_module[candidate]
    return None


def cycles(graph: ImportGraph) -> List[List[str]]:
    """Return simple cycles, each rotated to its lexicographically first node."""
    found: Set[tuple] = set()
    for start in sorted(graph.nodes):
        stack = [(start, [start])]
        while stack:
            node, path = stack.pop()
            for target in sorted(graph.edges.get(node, ())):
                if target == start and len(path) > 1:
                    found.add(tuple(path))
                elif target not in path:
                    stack.append((target, path + [target]))
    normalised = []
    for cycle in found:
        index = cycle.index(min(cycle))
        normalised.append(list(cycle[index:] + cycle[:index]))
    return sorted(normalised)


def blast_radius(graph: ImportGraph, node: str, *, depth: int = 2) -> Dict[str, Any]:
    if node not in graph.nodes:
        raise KeyError("unknown node: %s" % node)
    reverse: Dict[str, Set[str]] = {name: set() for name in graph.nodes}
    for source, targets in graph.edges.items():
        for target in targets:
            reverse.setdefault(target, set()).add(source)
    seen = {node}
    frontier = {node}
    for _ in range(max(1, depth)):
        nxt = set()
        for current in frontier:
            nxt |= reverse.get(current, set()) - seen
        seen |= nxt
        frontier = nxt
    return {"node": node, "depth": depth, "affected": sorted(seen - {node}),
            "count": len(seen) - 1}