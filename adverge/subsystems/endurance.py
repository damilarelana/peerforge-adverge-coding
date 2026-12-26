"""Endurance metrics (Part 131, Part 215).

Long-run success and latency by window, with a trend slope. A single bad window
is not a regression; the report names the window and the slope, and only calls a
decline when the slope is negative across enough windows.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Sequence


@dataclass(frozen=True)
class Window:
    label: str
    successes: int
    attempts: int
    mean_seconds: float

    def __post_init__(self) -> None:
        if self.attempts < 0 or self.successes < 0:
            raise ValueError("counts must be non-negative")
        if self.successes > self.attempts:
            raise ValueError("successes cannot exceed attempts")
        if self.mean_seconds < 0:
            raise ValueError("mean_seconds must be non-negative")

    @property
    def rate(self) -> float:
        return round(self.successes / self.attempts, 4) if self.attempts else 0.0

    def as_dict(self) -> Dict[str, Any]:
        return {"window": self.label, "successes": self.successes,
                "attempts": self.attempts, "rate": self.rate,
                "mean_seconds": self.mean_seconds}


def _slope(values: Sequence[float]) -> float:
    n = len(values)
    if n < 2:
        return 0.0
    mean_x = (n - 1) / 2.0
    mean_y = sum(values) / n
    numerator = sum((index - mean_x) * (value - mean_y)
                    for index, value in enumerate(values))
    denominator = sum((index - mean_x) ** 2 for index in range(n))
    return round(numerator / denominator, 6) if denominator else 0.0


def report(windows: Iterable[Window], *, minimum_windows: int = 3) -> Dict[str, Any]:
    rows = list(windows)
    if not rows:
        return {"windows": 0, "ok": False, "note": "no windows observed"}
    rates = [row.rate for row in rows]
    latencies = [row.mean_seconds for row in rows]
    rate_slope = _slope(rates)
    latency_slope = _slope(latencies)
    declining = len(rows) >= minimum_windows and rate_slope < 0
    return {"windows": len(rows), "rows": [row.as_dict() for row in rows],
            "overall_rate": round(sum(row.successes for row in rows)
                                  / max(1, sum(row.attempts for row in rows)), 4),
            "rate_slope": rate_slope, "latency_slope": latency_slope,
            "declining": declining,
            "state": "declining" if declining else
                     "improving" if rate_slope > 0 else "stable"}
