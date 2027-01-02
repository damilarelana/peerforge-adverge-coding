"""Roofline observatory (Part 215).

Places a run on the roofline from its arithmetic intensity and measured
throughput, then classifies it as memory-bound or compute-bound. An intensity of
zero cannot be placed and is reported as unclassifiable.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

PEAK_TFLOPS = 100.0
BANDWIDTH_GBPS = 1000.0


@dataclass(frozen=True)
class Point:
    operations: float
    bytes_moved: float
    seconds: float

    def __post_init__(self) -> None:
        if self.operations < 0 or self.bytes_moved < 0:
            raise ValueError("operations and bytes must be non-negative")
        if self.seconds <= 0:
            raise ValueError("seconds must be positive")

    @property
    def intensity(self) -> float:
        return self.operations / self.bytes_moved if self.bytes_moved else float("inf")

    @property
    def achieved_tflops(self) -> float:
        return self.operations / self.seconds / 1e12


def roofline(point: Point, *, peak_tflops: float = PEAK_TFLOPS,
             bandwidth_gbps: float = BANDWIDTH_GBPS) -> Dict[str, Any]:
    if peak_tflops <= 0 or bandwidth_gbps <= 0:
        raise ValueError("device limits must be positive")
    ridge = (peak_tflops * 1e12) / (bandwidth_gbps * 1e9)
    intensity = point.intensity
    if intensity == float("inf"):
        attainable: Optional[float] = peak_tflops
        bound = "compute"
    else:
        attainable = min(peak_tflops, intensity * bandwidth_gbps / 1e3)
        bound = "memory" if intensity < ridge else "compute"
    efficiency = (point.achieved_tflops / attainable) if attainable else 0.0
    return {"intensity": round(intensity, 4) if intensity != float("inf") else None,
            "ridge_point": round(ridge, 4), "attainable_tflops": round(attainable, 4),
            "achieved_tflops": round(point.achieved_tflops, 6),
            "bound": bound, "efficiency": round(min(efficiency, 1.0), 4),
            "unclassifiable": intensity == float("inf")}
