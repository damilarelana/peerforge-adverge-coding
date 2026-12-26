"""Latency measurement (Part 131).

Summarises observed latency samples. An empty sample set has no percentiles; it
is not reported as zero latency.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def summarise(samples: Iterable[float], *, slo_ms: float = 250.0) -> Dict[str, Any]:
    rows = sorted(float(value) for value in samples)
    if not rows:
        return {"samples": 0, "p50": None, "p95": None, "within_slo": None}
    def pct(fraction: float) -> float:
        index = min(len(rows) - 1, max(0, int(round(fraction * (len(rows) - 1)))))
        return round(rows[index], 4)
    return {"samples": len(rows), "p50": pct(0.5), "p95": pct(0.95),
            "max": round(rows[-1], 4), "within_slo": rows[-1] <= slo_ms}
