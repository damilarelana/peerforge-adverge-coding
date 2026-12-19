"""Micro-benchmark harness (Part 122).

Times a callable over N iterations with a warm-up and reports measured
statistics. A benchmark of zero iterations raises; it does not report 0 ns.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, List


@dataclass(frozen=True)
class BenchResult:
    iterations: int
    mean_seconds: float
    p50_seconds: float
    p95_seconds: float
    max_seconds: float
    total_seconds: float

    def as_dict(self) -> Dict[str, Any]:
        return {"iterations": self.iterations,
                "mean_seconds": round(self.mean_seconds, 9),
                "p50_seconds": round(self.p50_seconds, 9),
                "p95_seconds": round(self.p95_seconds, 9),
                "max_seconds": round(self.max_seconds, 9),
                "total_seconds": round(self.total_seconds, 9)}


def _percentile(sorted_values: List[float], fraction: float) -> float:
    if not sorted_values:
        return 0.0
    index = min(len(sorted_values) - 1,
                max(0, int(round(fraction * (len(sorted_values) - 1)))))
    return sorted_values[index]


def run(function: Callable[[], Any], *, iterations: int = 100,
        warmup: int = 3) -> BenchResult:
    if iterations < 1:
        raise ValueError("iterations must be >= 1")
    if warmup < 0:
        raise ValueError("warmup must be non-negative")
    for _ in range(warmup):
        function()
    samples: List[float] = []
    for _ in range(iterations):
        started = time.perf_counter()
        function()
        samples.append(time.perf_counter() - started)
    samples.sort()
    total = sum(samples)
    return BenchResult(iterations, total / iterations,
                       _percentile(samples, 0.5), _percentile(samples, 0.95),
                       samples[-1], total)
