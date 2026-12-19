"""Decision maze map (Part 66, Part 76).

The maze is the ExecuGraph re-projected as reachable decisions: depth from
START, dead ends, and the paths between two nodes. A node unreachable from START
is reported as an orphan instead of being silently drawn.
"""
from __future__ import annotations

from collections import deque
from typing import Any, Dict, List, Mapping, Optional, Sequence


def _edges(graph: Mapping[str, Any]) -> List[tuple]:
    rows = []
    for edge in graph.get("edges", []):
        if isinstance(edge, (list, tuple)) and len(edge) >= 2:
            rows.append((str(edge[0]), str(edge[1])))
        elif isinstance(edge, Mapping):
            rows.append((str(edge.get("from", edge.get("source", ""))),
                         str(edge.get("to", edge.get("target", "")))))
    return [(source, target) for source, target in rows if source and target]


def build_maze(graph: Mapping[str, Any], *, start: str = "START") -> Dict[str, Any]:
    nodes = graph.get("nodes", {})
    names = list(nodes) if isinstance(nodes, Mapping) else [
        str(node.get("id", "")) for node in nodes]
    edges = _edges(graph)
    adjacency: Dict[str, List[str]] = {name: [] for name in names if name}
    for source, target in edges:
        adjacency.setdefault(source, []).append(target)
        adjacency.setdefault(target, [])
    depth: Dict[str, int] = {}
    queue = deque([(start, 0)])
    seen = {start}
    while queue:
        node, level = queue.popleft()
        depth[node] = level
        for target in sorted(adjacency.get(node, [])):
            if target not in seen:
                seen.add(target)
                queue.append((target, level + 1))
    orphans = sorted(name for name in adjacency if name not in seen)
    dead_ends = sorted(name for name in seen
                       if not [target for target in adjacency.get(name, [])
                               if target in seen])
    return {
        "start": start,
        "nodes": len(adjacency),
        "reachable": len(seen),
        "max_depth": max(depth.values()) if depth else 0,
        "depth": dict(sorted(depth.items())),
        "dead_ends": dead_ends,
        "orphans": orphans,
        "edges": len(edges),
    }


def find_path(graph: Mapping[str, Any], start: str, end: str) -> List[str]:
    adjacency: Dict[str, List[str]] = {}
    for source, target in _edges(graph):
        adjacency.setdefault(source, []).append(target)
    queue = deque([[start]])
    seen = {start}
    while queue:
        path = queue.popleft()
        node = path[-1]
        if node == end:
            return path
        for target in sorted(adjacency.get(node, [])):
            if target not in seen:
                seen.add(target)
                queue.append(path + [target])
    return []


def from_execugraph(payload: Mapping[str, Any], *, start: str = "START") -> Dict[str, Any]:
    return build_maze(payload, start=start)