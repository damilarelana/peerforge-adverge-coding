"""Cost guard (Part 209-ADDENDUM, SYS-17).

Projects spend from the observed rate and refuses a next step whose projected
total crosses the cap. A cap hit is a reported state (`BUDGET_STOPPED`), never
a quiet completion, and an unknown rate is not treated as zero.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class CostGuard:
    cap_usd: float
    spent_usd: float = 0.0
    _steps: int = 0

    def __post_init__(self) -> None:
        if self.cap_usd <= 0:
            raise ValueError("cap must be positive")
        if self.spent_usd < 0:
            raise ValueError("spent must be non-negative")
        self._steps = 1 if self.spent_usd else 0

    def charge(self, usd: float) -> Dict[str, Any]:
        if usd < 0:
            raise ValueError("charge must be non-negative")
        self.spent_usd = round(self.spent_usd + float(usd), 8)
        self._steps += 1
        return self.status()

    def projected_next(self) -> Optional[float]:
        if not self._steps:
            return None
        average = self.spent_usd / self._steps
        return round(self.spent_usd + average, 8)

    def allows(self, next_cost: float) -> bool:
        if next_cost < 0:
            raise ValueError("next_cost must be non-negative")
        return self.spent_usd + float(next_cost) <= self.cap_usd

    def status(self) -> Dict[str, Any]:
        stopped = self.spent_usd > self.cap_usd
        ratio = round(self.spent_usd / self.cap_usd, 4)
        return {"state": "BUDGET_STOPPED" if stopped else
                "WARNING" if ratio >= 0.9 else "OK",
                "completed": False, "quiet": False,
                "spent_usd": self.spent_usd, "cap_usd": self.cap_usd,
                "ratio": ratio, "projected_next": self.projected_next()}
