"""Soak monitor (Part 227).

Tracks a long-running soak: samples over time and reports drift. Fewer than the
required samples is `insufficient`, not stable.
"""
from __future__ import annotations

from typing import Any, Dict, List


class SoakMonitor:
    def __init__(self, *, minimum_samples: int = 3):
        if minimum_samples < 1:
            raise ValueError("minimum_samples must be >= 1")
        self.minimum_samples = minimum_samples
        self.samples: List[float] = []

    def observe(self, value: float) -> None:
        self.samples.append(float(value))

    def report(self, *, tolerance: float = 0.1) -> Dict[str, Any]:
        if len(self.samples) < self.minimum_samples:
            return {"state": "insufficient", "samples": len(self.samples)}
        first, last = self.samples[0], self.samples[-1]
        drift = abs(last - first) / abs(first) if first else float("inf")
        return {"state": "stable" if drift <= tolerance else "drifting",
                "samples": len(self.samples), "drift": round(drift, 4)}
