"""Swarm graph analysis (Part 133).

Computes fan-in and fan-out and reports isolated agents. An isolated agent is
listed; it is not treated as a failure on its own.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def _analyse_python(nodes: Iterable[str], edges: Iterable[Mapping[str, str]]) -> Dict[str, Any]:
    names = sorted({str(node) for node in nodes})
    rows = [{"from": str(edge["from"]), "to": str(edge["to"])} for edge in edges]
    fan_out = {name: 0 for name in names}
    fan_in = {name: 0 for name in names}
    for edge in rows:
        if edge["from"] in fan_out:
            fan_out[edge["from"]] += 1
        if edge["to"] in fan_in:
            fan_in[edge["to"]] += 1
    isolated = [name for name in names if fan_in[name] == 0 and fan_out[name] == 0]
    return {"nodes": len(names), "edges": len(rows), "fan_out": fan_out,
            "fan_in": fan_in, "isolated": isolated}


try:  # PART 366: one index, one pass; the dict above stays the authority
    from adverge.native import graph as _native_graph
except Exception:  # pragma: no cover
    _native_graph = None


def analyse(nodes, edges):
    """Fan-out/fan-in per declared endpoint. Native answers, or the Python body does."""
    if _native_graph is not None:
        native = _native_graph.analyse(nodes, edges)
        if native is not None:
            return native
    return _analyse_python(nodes, edges)
