"""Structural convergence (Part 133).

Measures whether agent outputs converge in structure (headings and bullet shape)
rather than wording. A report names the structural signature counts.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Mapping

HEADING = re.compile(r"^\s*#{1,6}\s+\S+")


def _signature_python(text: str) -> str:
    rows = [line.strip() for line in (text or "").splitlines() if line.strip()]
    parts = []
    for line in rows:
        if HEADING.match(line):
            parts.append("h")
        elif line.lstrip().startswith(("-", "*")):
            parts.append("b")
        else:
            parts.append("p")
    return "".join(parts)


def _report_python(outputs: Mapping[str, str], *, threshold: float = 0.7) -> Dict[str, Any]:
    signatures = {name: signature(text) for name, text in outputs.items()}
    if not signatures:
        return {"agents": 0, "converged": False}
    counts: Dict[str, int] = {}
    for value in signatures.values():
        counts[value] = counts.get(value, 0) + 1
    share = max(counts.values()) / len(signatures)
    return {"agents": len(signatures), "signatures": signatures,
            "share": round(share, 4), "converged": round(share, 4) >= threshold}


try:  # PART 366: the native kernel answers the same two questions
    from adverge.native import graph as _native_graph
except Exception:  # pragma: no cover
    _native_graph = None


def signature(text: str) -> str:
    """A structural signature. Native and Python agree on the string, or Python answers."""
    if _native_graph is not None:
        native = _native_graph.signature(text)
        if native is not None:
            return native
    return _signature_python(text)


def report(outputs: Mapping[str, str], *, threshold: float = 0.7) -> Dict[str, Any]:
    """The convergence report. An empty mapping keeps the Python shape `{agents, converged}`."""
    if _native_graph is not None and outputs:
        native = _native_graph.report(outputs, threshold=threshold)
        if native is not None:
            return native
    return _report_python(outputs, threshold=threshold)
