"""Hardware profile (Part 122, Part 215).

Describes declared device limits. A missing limit is None, and a planner must
treat None as unknown, never as unlimited.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class Hardware:
    cpu_cores: Optional[int] = None
    memory_mb: Optional[int] = None
    gpu_memory_mb: Optional[int] = None

    def as_dict(self) -> Dict[str, Any]:
        return {"cpu_cores": self.cpu_cores, "memory_mb": self.memory_mb,
                "gpu_memory_mb": self.gpu_memory_mb,
                "known": [key for key, value in self.as_dict().items()
                          if key != "known" and value is not None]}

    def fits(self, *, needs_memory_mb: int, needs_gpu_mb: int = 0) -> Dict[str, Any]:
        if needs_memory_mb < 0 or needs_gpu_mb < 0:
            raise ValueError("needs must be non-negative")
        if self.memory_mb is None or (needs_gpu_mb and self.gpu_memory_mb is None):
            return {"fits": None, "reason": "unknown device limit"}
        if needs_memory_mb > self.memory_mb:
            return {"fits": False, "reason": "memory"}
        if needs_gpu_mb and needs_gpu_mb > self.gpu_memory_mb:
            return {"fits": False, "reason": "gpu memory"}
        return {"fits": True, "reason": ""}
