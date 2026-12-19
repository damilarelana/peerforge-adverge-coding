"""Critique matrix — lens x severity aggregation for the GUI (Part 130)."""
from __future__ import annotations

from collections import Counter
from typing import Any, Dict, Iterable, List, Mapping

LENSES = ("correctness", "security", "performance", "readability", "generality")
SEVERITIES = ("high", "medium", "low")


def build_matrix(objections: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    """Count objections per (lens, severity) cell; deterministic ordering."""
    cells = {lens: {severity: 0 for severity in SEVERITIES} for lens in LENSES}
    counts = Counter()
    for objection in objections:
        lens = str(objection.get("lens", "correctness"))
        severity = str(objection.get("severity", "medium"))
        if lens not in cells:
            lens = "correctness"
        if severity not in SEVERITIES:
            severity = "medium"
        cells[lens][severity] += 1
        counts[lens] += 1
    return {"lenses": list(LENSES), "severities": list(SEVERITIES),
            "cells": cells, "totals": dict(counts),
            "total": sum(counts.values())}


def summarize(objections: Iterable[Mapping[str, Any]]) -> List[str]:
    matrix = build_matrix(objections)
    lines = []
    for lens in matrix["lenses"]:
        row = matrix["cells"][lens]
        if any(row.values()):
            lines.append("%s: %d high, %d medium, %d low"
                         % (lens, row["high"], row["medium"], row["low"]))
    return lines