"""Named overlays: blast radius and cognitive load (Part 223).

Both overlays are arithmetic over data the caller already has. They do not read
files and do not call a model, so a number shown in the UI can be recomputed by
hand from the same inputs.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping

from adverge.overlays.import_graph import ImportGraph, blast_radius

LOAD_WEIGHTS = {
    "panels": 2.0,
    "columns": 1.5,
    "controls": 1.0,
    "links": 0.5,
}
LOAD_CAP = 100.0


def blast_radius_overlay(graph: ImportGraph, node: str, *,
                         depth: int = 2) -> Dict[str, Any]:
    report = blast_radius(graph, node, depth=depth)
    rings = []
    seen = {node}
    frontier = {node}
    reverse: Dict[str, set] = {name: set() for name in graph.nodes}
    for source, targets in graph.edges.items():
        for target in targets:
            reverse.setdefault(target, set()).add(source)
    for ring in range(1, max(1, depth) + 1):
        nxt = set()
        for current in frontier:
            nxt |= reverse.get(current, set()) - seen
        if not nxt:
            break
        seen |= nxt
        rings.append({"ring": ring, "nodes": sorted(nxt), "count": len(nxt)})
        frontier = nxt
    return {"overlay": "blast-radius", "node": node, "rings": rings,
            "affected": report["count"]}


def cognitive_load(counts: Mapping[str, int], *,
                   weights: Mapping[str, float] = LOAD_WEIGHTS) -> Dict[str, Any]:
    parts = []
    total = 0.0
    for kind, weight in sorted(weights.items()):
        count = int(counts.get(kind, 0))
        if count < 0:
            raise ValueError("counts must be non-negative")
        contribution = count * float(weight)
        total += contribution
        parts.append({"kind": kind, "count": count, "weight": weight,
                      "contribution": round(contribution, 3)})
    ratio = round(min(1.0, total / LOAD_CAP), 4)
    if ratio >= 0.85:
        label = "overloaded"
    elif ratio >= 0.6:
        label = "dense"
    elif ratio >= 0.3:
        label = "moderate"
    else:
        label = "light"
    return {"overlay": "cognitive-load", "total": round(total, 3),
            "ratio": ratio, "label": label, "parts": parts}


def build(view: Mapping[str, Any], graph: ImportGraph | None = None) -> Dict[str, Any]:
    overlays: Dict[str, Any] = {}
    if graph is not None and view.get("node"):
        overlays["blast-radius"] = blast_radius_overlay(
            graph, str(view["node"]), depth=int(view.get("depth", 2)))
    if "counts" in view:
        overlays["cognitive-load"] = cognitive_load(view["counts"])
    return {"view": view.get("id", ""), "overlays": overlays,
            "count": len(overlays)}