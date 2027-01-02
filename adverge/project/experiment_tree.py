"""Experiment tree (Part 220).

Runs and their variants form a tree, not a list: a replay is a child of its
source, a sweep point is a child of its sweep. The tree refuses a parent that
does not exist, so the structure cannot become a set of dangling references.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


class TreeError(ValueError):
    """Invalid node or parent."""


@dataclass
class Node:
    id: str
    kind: str = "run"
    status: str = "unknown"
    parent: Optional[str] = None
    meta: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "kind": self.kind, "status": self.status,
                "parent": self.parent, "meta": dict(self.meta)}


class ExperimentTree:
    def __init__(self):
        self._nodes: Dict[str, Node] = {}

    def add(self, node: Node) -> Node:
        if not node.id:
            raise TreeError("node id is required")
        if node.id in self._nodes:
            raise TreeError("node already exists: %s" % node.id)
        if node.parent is not None and node.parent not in self._nodes:
            raise TreeError("unknown parent: %s" % node.parent)
        self._nodes[node.id] = node
        return node

    def get(self, node_id: str) -> Optional[Node]:
        return self._nodes.get(node_id)

    def roots(self) -> List[Node]:
        return sorted((node for node in self._nodes.values()
                       if node.parent is None), key=lambda node: node.id)

    def children(self, node_id: str) -> List[Node]:
        if node_id not in self._nodes:
            raise TreeError("unknown node: %s" % node_id)
        return sorted((node for node in self._nodes.values()
                       if node.parent == node_id), key=lambda node: node.id)

    def path(self, node_id: str) -> List[str]:
        if node_id not in self._nodes:
            raise TreeError("unknown node: %s" % node_id)
        trail = []
        current: Optional[Node] = self._nodes[node_id]
        while current is not None:
            trail.append(current.id)
            current = self._nodes.get(current.parent) if current.parent else None
        return list(reversed(trail))

    def leaves(self) -> List[Node]:
        parents = {node.parent for node in self._nodes.values() if node.parent}
        return sorted((node for node in self._nodes.values()
                       if node.id not in parents), key=lambda node: node.id)

    def depth(self, node_id: str) -> int:
        return len(self.path(node_id)) - 1

    def update_status(self, node_id: str, status: str) -> Node:
        node = self._nodes.get(node_id)
        if node is None:
            raise TreeError("unknown node: %s" % node_id)
        node.status = str(status)
        return node

    def to_dict(self) -> Dict[str, Any]:
        return {"nodes": [node.as_dict() for node in
                          sorted(self._nodes.values(), key=lambda node: node.id)]}

    @classmethod
    def from_dict(cls, payload: Dict[str, Any]) -> "ExperimentTree":
        tree = cls()
        rows = payload.get("nodes", [])
        pending = [dict(row) for row in rows]
        # Parents may appear after children in the payload; retry in passes.
        while pending:
            progressed = False
            for row in list(pending):
                parent = row.get("parent")
                if parent is None or parent in tree._nodes:
                    tree.add(Node(id=str(row["id"]),
                                  kind=str(row.get("kind", "run")),
                                  status=str(row.get("status", "unknown")),
                                  parent=parent,
                                  meta=dict(row.get("meta", {}))))
                    pending.remove(row)
                    progressed = True
            if not progressed:
                raise TreeError("unresolvable parent in tree payload")
        return tree