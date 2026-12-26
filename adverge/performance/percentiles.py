"""Percentiles and SLO checks (Part 215).

Latency is judged at the tail, not the mean. Interpolation matches the
"linear" method so a p95 computed here equals a p95 computed by the dashboard.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Sequence


def _sorted(values: Iterable[float]) -> List[float]:
    rows = [float(value) for value in values]
    if not rows:
        raise ValueError("percentile requires at least one value")
    return sorted(rows)


def percentile(values: Iterable[float], p: float) -> float:
    """Linear-interpolated percentile; ``p`` in [0, 100]."""
    if not 0.0 <= float(p) <= 100.0:
        raise ValueError("p must be in [0, 100]")
    rows = _sorted(values)
    if len(rows) == 1:
        return rows[0]
    rank = (len(rows) - 1) * float(p) / 100.0
    low = int(rank)
    high = min(low + 1, len(rows) - 1)
    weight = rank - low
    return round(rows[low] * (1.0 - weight) + rows[high] * weight, 6)


def summary(values: Iterable[float]) -> Dict[str, Any]:
    rows = _sorted(values)
    return {
        "count": len(rows),
        "min": rows[0],
        "max": rows[-1],
        "mean": round(sum(rows) / len(rows), 6),
        "p50": percentile(rows, 50),
        "p95": percentile(rows, 95),
        "p99": percentile(rows, 99),
    }


def histogram(values: Iterable[float], *, bucket: float = 10.0) -> Dict[str, int]:
    if bucket <= 0:
        raise ValueError("bucket must be positive")
    buckets: Dict[str, int] = {}
    for value in values:
        index = int(float(value) // bucket)
        label = "%d-%d" % (index * bucket, (index + 1) * bucket)
        buckets[label] = buckets.get(label, 0) + 1
    return dict(sorted(buckets.items(), key=lambda row: int(row[0].split("-")[0])))


def slo_check(values: Iterable[float], *, quantile: float = 95.0,
              target_ms: float) -> Dict[str, Any]:
    observed = percentile(values, quantile)
    return {"quantile": quantile, "observed_ms": observed,
            "target_ms": float(target_ms), "ok": observed <= float(target_ms)}