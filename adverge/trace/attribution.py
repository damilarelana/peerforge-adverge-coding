"""Trace attribution (Part 227).

Attributes trace time to stages and reports shares. An empty trace has no
attribution; it is not reported as zero everywhere.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def attribute(spans: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    totals: Dict[str, float] = {}
    for span in spans:
        stage = str(span.get("stage", "unknown"))
        totals[stage] = round(totals.get(stage, 0.0) + max(0.0, float(span.get("seconds", 0.0))), 6)
    if not totals:
        return {"stages": 0, "total_seconds": 0.0, "shares": {}}
    total = sum(totals.values())
    return {"stages": len(totals), "total_seconds": round(total, 6),
            "shares": {stage: round(seconds / total, 4)
                       for stage, seconds in sorted(totals.items())}}
