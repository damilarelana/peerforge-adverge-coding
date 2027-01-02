"""Trace-to-maze mapping (Part 216, Part 227).

Maps trace events into a node/edge maze so a run can be inspected as a graph:
each unique event key is a node, consecutive events form edges, and the path is
the sequence of node ids. An event with no key cannot be placed and is reported.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional


@dataclass
class Maze:
    nodes: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    edges: List[Dict[str, str]] = field(default_factory=list)
    path: List[str] = field(default_factory=list)
    unplaced: List[int] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {"nodes": self.nodes, "edges": self.edges,
                "path": self.path, "unplaced": self.unplaced,
                "size": len(self.nodes)}


def _key(event: Mapping[str, Any], index: int) -> Optional[str]:
    kind = event.get("kind") or event.get("event") or event.get("type")
    detail = event.get("detail") or event.get("id") or event.get("stage")
    if kind is None and detail is None:
        return None
    return "%s:%s" % (kind or "event", detail if detail is not None else index)


def build(events: Iterable[Mapping[str, Any]]) -> Maze:
    maze = Maze()
    previous: Optional[str] = None
    for index, event in enumerate(events):
        key = _key(event, index)
        if key is None:
            maze.unplaced.append(index)
            continue
        maze.nodes.setdefault(key, {"kind": event.get("kind", "event"),
                                    "visits": 0})
        maze.nodes[key]["visits"] += 1
        maze.path.append(key)
        if previous is not None and previous != key:
            edge = {"from": previous, "to": key}
            if edge not in maze.edges:
                maze.edges.append(edge)
        previous = key
    return maze


def to_dot(maze: Maze) -> str:
    lines = ["digraph trace {"]
    for key in sorted(maze.nodes):
        label = json.dumps(key)[1:-1].replace('"', "'")
        lines.append('  "%s" [label="%s"];' % (key.replace('"', "'"), label))
    for edge in maze.edges:
        lines.append('  "%s" -> "%s";' % (edge["from"].replace('"', "'"),
                                          edge["to"].replace('"', "'")))
    lines.append("}")
    return "\n".join(lines)
