"""Drift sampling (Part 325).

Takes deterministic samples from a stream with a fixed stride. An empty stream
produces no samples, not a fabricated baseline.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def sample(values: Iterable[float], *, stride: int = 1) -> Dict[str, Any]:
    if stride < 1:
        raise ValueError("stride must be >= 1")
    rows = list(values)
    picked = [float(value) for index, value in enumerate(rows)
              if index % stride == 0]
    return {"values": picked, "count": len(picked), "observed": bool(picked)}
