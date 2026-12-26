"""MDA proposals (Part 43).

Proposes model moves from observed coupling: high instability suggests a facade,
high afferent suggests a stable core. One proposal per finding, with the metric.
"""
from __future__ import annotations

from typing import Any, Dict, Mapping


def propose(metrics: Mapping[str, Mapping[str, float]]) -> Dict[str, Any]:
    proposals = []
    for module, row in sorted(metrics.items()):
        instability = float(row.get("instability", 0.0))
        afferent = int(row.get("afferent", 0))
        if instability > 0.8:
            proposals.append({"module": module, "move": "introduce-facade",
                              "metric": "instability", "value": instability})
        elif afferent >= 5:
            proposals.append({"module": module, "move": "stabilize-core",
                              "metric": "afferent", "value": afferent})
    return {"proposals": proposals, "count": len(proposals)}
