"""Trace tree projection (Part 76).

A graph becomes a tree when each node is reported under its first parent. Nodes
with several parents are reported as shared, not duplicated; that is the
difference between a tree view and a lie.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping


def build_tree(graph: Mapping[str, Any], *, root: str = "START") -> Dict[str, Any]:
    nodes = graph.get("nodes", {})
    names = set(nodes) if isinstance(nodes, Mapping) else {
        str(node.get("id", "")) for node in nodes if node.get("id")}
    parents: Dict[str, List[str]] = {name: [] for name in names}
    for edge in graph.get("edges", []):
        if isinstance(edge, (list, tuple)) and len(edge) >= 2:
            source, target = str(edge[0]), str(edge[1])
        elif isinstance(edge, Mapping):
            source = str(edge.get("from", edge.get("source", "")))
            target = str(edge.get("to", edge.get("target", "")))
        else:
            continue
        if source in names and target in names:
            parents[target].append(source)
    children: Dict[str, List[str]] = {name: [] for name in names}
    shared = []
    for target, sources in sorted(parents.items()):
        if not sources:
            continue
        if len(sources) > 1:
            shared.append({"node": target, "parents": sorted(sources)})
        first = sorted(sources)[0]
        children[first].append(target)
    depth: Dict[str, int] = {}
    queue = [(root, 0)]
    while queue:
        node, level = queue.pop(0)
        if node in depth:
            continue
        depth[node] = level
        for child in children.get(node, []):
            queue.append((child, level + 1))
    orphans = sorted(name for name in names if name not in depth)
    return {"root": root, "children": {k: sorted(v) for k, v in children.items()
                                       if v},
            "depth": dict(sorted(depth.items())),
            "shared": shared, "orphans": orphans,
            "nodes": len(names)}


def path_to(graph: Mapping[str, Any], node: str, *, root: str = "START") -> List[str]:
    tree = build_tree(graph, root=root)
    parents: Dict[str, str] = {}
    for parent, kids in tree["children"].items():
        for child in kids:
            parents.setdefault(child, parent)
    trail = []
    current = node
    while current != root and current in parents:
        trail.append(current)
        current = parents[current]
    if current != root:
        return []
    trail.append(root)
    return list(reversed(trail))