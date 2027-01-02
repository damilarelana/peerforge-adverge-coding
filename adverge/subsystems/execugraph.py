"""ExecuGraph — the authoritative phase-transition record (Part 3.5).

Invariants enforced here:

GRAPH-1  ``execugraph.json`` is the authoritative phase record.
GRAPH-2  A node that reached ``completed`` or ``failed`` is immutable.
GRAPH-3  A transition may only follow a declared edge.
GRAPH-4  Every phase execution updates the graph.
GRAPH-5  ``INGESTION`` exists before any mode work.
GRAPH-6  Every transition is emitted to the SSE bus when one is bound.
GRAPH-7  ``validate()`` proves a full START -> FINAL_OUTPUT path.
GRAPH-8  ``metrics`` is optional and additive.
GRAPH-11 Metric computation is deterministic and idempotent.
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

TERMINAL = ("completed", "failed")
STATUSES = ("pending", "active", "completed", "failed")


class GraphError(ValueError):
    """A transition that violates GRAPH-2 or GRAPH-3."""


class ExecuGraph:
    """Thread-safe, append-only node/edge graph persisted as JSON."""

    def __init__(self, task_id: str, task_dir: Path, *, autosave: bool = True,
                 on_transition=None):
        self.task_id = task_id
        self.task_dir = Path(task_dir)
        self.task_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.task_dir / "execugraph.json"
        self.autosave = autosave
        self.on_transition = on_transition
        self._lock = threading.RLock()
        self._nodes: Dict[str, Dict[str, Any]] = {}
        self._edges: List[List[str]] = []
        self._seq = 0
        if self.path.exists():
            try:
                self._load(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                # A corrupt graph is rebuilt rather than silently trusted.
                self._nodes, self._edges, self._seq = {}, [], 0

    # ------------------------------------------------------------- loading
    def _load(self, raw: str) -> None:
        data = json.loads(raw)
        nodes = data.get("nodes", {})
        if isinstance(nodes, dict):
            self._nodes = nodes
        else:  # legacy list form
            self._nodes = {n["id"]: n for n in nodes}
        self._edges = [list(e) for e in data.get("edges", [])]
        self._seq = int(data.get("seq", 0))

    # ------------------------------------------------------------- writing
    def add_node(self, node_id: str, node_type: str,
                 dependencies: Optional[Iterable[str]] = None,
                 metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create a pending node; dependencies must already exist."""
        with self._lock:
            if node_id in self._nodes:
                raise GraphError("node already exists: %s" % node_id)
            deps = list(dependencies or [])
            for dep in deps:
                if dep not in self._nodes:
                    raise GraphError("unknown dependency %s for %s" % (dep, node_id))
            node = {"id": node_id, "type": node_type, "status": "pending",
                    "meta": dict(metadata or {}), "dependencies": deps}
            self._nodes[node_id] = node
            for dep in deps:
                self._edges.append([dep, node_id])
            self._emit("graph_node_added", {"node": node_id, "type": node_type})
            if self.autosave:
                self.save()
            return node

    def update_node(self, node_id: str, status: str,
                    metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Move a node to ``status``. Terminal states are immutable (GRAPH-2)."""
        with self._lock:
            if status not in STATUSES:
                raise GraphError("unknown status: %s" % status)
            node = self._nodes.get(node_id)
            if node is None:
                raise GraphError("unknown node: %s" % node_id)
            if node["status"] in TERMINAL:
                raise GraphError(
                    "node %s is %s and immutable (GRAPH-2)" % (node_id, node["status"]))
            if status == "active":
                for dep in node.get("dependencies", []):
                    if self._nodes[dep]["status"] not in TERMINAL:
                        raise GraphError(
                            "node %s blocked by unfinished dependency %s (GRAPH-3)"
                            % (node_id, dep))
            node["status"] = status
            if metadata:
                node.setdefault("meta", {}).update(metadata)
            self._seq += 1
            self._emit("graph_transition",
                       {"node": node_id, "status": status,
                        "meta": dict(node.get("meta", {}))})
            if self.autosave:
                self.save()
            return node

    # ------------------------------------------------------------- queries
    def node(self, node_id: str) -> Optional[Dict[str, Any]]:
        return self._nodes.get(node_id)

    def nodes(self) -> Dict[str, Dict[str, Any]]:
        with self._lock:
            return json.loads(json.dumps(self._nodes))

    def edges(self) -> List[List[str]]:
        with self._lock:
            return [list(e) for e in self._edges]

    def get_path(self, end: str = "FINAL_OUTPUT") -> List[str]:
        """Longest declared path START -> ``end``; empty when unreachable."""
        with self._lock:
            if "START" not in self._nodes or end not in self._nodes:
                return []
            best: List[str] = []

            def walk(node: str, trail: List[str]) -> None:
                nonlocal best
                if node in trail:
                    return
                trail = trail + [node]
                if node == end:
                    if len(trail) > len(best):
                        best = trail
                    return
                for edge in self._edges:
                    if edge[0] == node:
                        walk(edge[1], trail)

            walk("START", [])
            return best

    def validate(self) -> List[str]:
        """GRAPH-7: return unmet requirements (empty means valid)."""
        problems: List[str] = []
        if "START" not in self._nodes:
            problems.append("missing START")
        if "FINAL_OUTPUT" not in self._nodes:
            problems.append("missing FINAL_OUTPUT")
        if not problems:
            path = self.get_path()
            if not path:
                problems.append("no START -> FINAL_OUTPUT path")
            elif self._nodes["FINAL_OUTPUT"]["status"] not in TERMINAL:
                problems.append("FINAL_OUTPUT is not terminal")
        return problems

    def compute_metrics(self) -> Dict[str, float]:
        """Deterministic graph metrics (GRAPH-9, GRAPH-11)."""
        with self._lock:
            nodes = list(self._nodes)
            edges = [e for e in self._edges if e[0] in self._nodes and e[1] in self._nodes]
            if not nodes:
                return {}
            successors: Dict[str, List[str]] = {n: [] for n in nodes}
            for src, dst in edges:
                successors[src].append(dst)

            # Enumerate all simple START-rooted paths (bounded graphs by design).
            paths: List[List[str]] = []

            def walk(node: str, trail: List[str]) -> None:
                if node in trail:
                    return
                trail = trail + [node]
                if not successors[node]:
                    paths.append(trail)
                    return
                for nxt in successors[node]:
                    walk(nxt, trail)

            if "START" in successors:
                walk("START", [])
            depth = max((len(p) for p in paths), default=1)
            longest = self.get_path()
            return {
                "graph_depth": depth,
                "total_nodes": len(nodes),
                "max_path_length": max((len(p) - 1 for p in paths), default=0),
                "avg_path_length": round(
                    sum(len(p) - 1 for p in paths) / len(paths), 4) if paths else 0.0,
                "communication_density": round(len(edges) / len(nodes), 4),
                "branching_factor": round(
                    sum(len(v) for v in successors.values()) / len(nodes), 4),
                "critical_path_length": max(len(longest) - 1, 0),
            }

    # ------------------------------------------------------------- persist
    def as_dict(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "task_id": self.task_id,
                "seq": self._seq,
                "nodes": json.loads(json.dumps(self._nodes)),
                "edges": [list(e) for e in self._edges],
                "metrics": self.compute_metrics(),
            }

    def save(self) -> Path:
        with self._lock:
            payload = json.dumps(self.as_dict(), indent=2, sort_keys=True)
        fd, tmp = tempfile.mkstemp(dir=str(self.task_dir), prefix=".execugraph-")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        return self.path

    # ------------------------------------------------------------- events
    def _emit(self, kind: str, payload: Dict[str, Any]) -> None:
        if self.on_transition is None:
            return
        try:
            self.on_transition({"type": kind, "task_id": self.task_id, **payload})
        except Exception:
            # Telemetry must never break execution (GRAPH-6 is best-effort).
            pass