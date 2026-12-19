"""GPU engine model (Part 215).

Computes an expected batch time from item cost and device throughput and refuses
a batch that exceeds the device memory budget. Estimates are labelled, not
measured.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass(frozen=True)
class GpuEngine:
    memory_mb: int = 8000
    throughput_items_per_second: float = 50.0

    def __post_init__(self) -> None:
        if self.memory_mb < 1 or self.throughput_items_per_second <= 0:
            raise ValueError("device limits must be positive")

    def plan(self, items: int, *, item_memory_mb: int = 10) -> Dict[str, Any]:
        if items < 0 or item_memory_mb <= 0:
            raise ValueError("items must be non-negative and memory positive")
        if items * item_memory_mb > self.memory_mb:
            return {"allowed": False, "reason": "batch exceeds device memory",
                    "needed_mb": items * item_memory_mb, "memory_mb": self.memory_mb}
        return {"allowed": True, "seconds": round(items / self.throughput_items_per_second, 4),
                "provenance": "derived"}
