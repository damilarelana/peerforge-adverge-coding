"""Analytical performance estimates (Part 215).

An estimate is not a measurement. This module computes a roofline-style bound
from declared inputs (bytes moved, operations, device bandwidth and peak
throughput) and labels the result `derived`. Nothing here reads a clock or
claims an observed latency.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

BYTES_PER_GB = 1_000_000_000
FLOPS_PER_TFLOPS = 1_000_000_000_000


@dataclass(frozen=True)
class Estimate:
    memory_seconds: float
    compute_seconds: float
    bound: str
    seconds: float
    provenance: str = "derived"

    def as_dict(self) -> Dict[str, Any]:
        return {"memory_seconds": round(self.memory_seconds, 6),
                "compute_seconds": round(self.compute_seconds, 6),
                "bound": self.bound, "seconds": round(self.seconds, 6),
                "provenance": self.provenance}


def estimate(*, bytes_moved: float, operations: float,
             bandwidth_gbps: float, peak_tflops: float) -> Estimate:
    if bytes_moved < 0 or operations < 0:
        raise ValueError("bytes and operations must be non-negative")
    if bandwidth_gbps <= 0 or peak_tflops <= 0:
        raise ValueError("device bandwidth and peak throughput must be positive")
    memory_seconds = bytes_moved / (bandwidth_gbps * BYTES_PER_GB)
    compute_seconds = operations / (peak_tflops * FLOPS_PER_TFLOPS)
    bound = "memory" if memory_seconds >= compute_seconds else "compute"
    return Estimate(memory_seconds, compute_seconds, bound,
                    max(memory_seconds, compute_seconds))


def batch_seconds(per_item: Estimate, items: int, *,
                  concurrency: int = 1) -> float:
    if items < 0:
        raise ValueError("items must be non-negative")
    if concurrency < 1:
        raise ValueError("concurrency must be >= 1")
    return round(per_item.seconds * items / concurrency, 6)
