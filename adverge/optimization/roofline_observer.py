"""Roofline observation (Part 215).

Accumulates samples of a run and reports the dominant bound over them. A sample
set with no samples is `unknown`; the observer does not report a bound it never
observed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List


@dataclass
class Observer:
    samples: List[Dict[str, Any]] = field(default_factory=list)

    def observe(self, sample: Dict[str, Any]) -> None:
        bound = sample.get("bound")
        if bound not in ("memory", "compute"):
            raise ValueError("sample bound must be memory or compute")
        self.samples.append(dict(sample))

    def summary(self) -> Dict[str, Any]:
        if not self.samples:
            return {"samples": 0, "bound": "unknown", "efficiency": None}
        memory = sum(1 for row in self.samples if row.get("bound") == "memory")
        efficiencies = [float(row.get("efficiency", 0.0)) for row in self.samples]
        return {"samples": len(self.samples), "bound": "memory" if memory > len(self.samples) / 2 else "compute",
                "memory_share": round(memory / len(self.samples), 4),
                "efficiency": round(sum(efficiencies) / len(efficiencies), 4)}
