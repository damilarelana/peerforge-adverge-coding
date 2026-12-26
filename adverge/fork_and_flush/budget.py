"""Fork budget (Part 325).

Tracks spend per fork and stops at the cap. A fork that reaches its cap is
`STOPPED`; it is not continued quietly.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class ForkBudget:
    cap_usd: float
    spent_usd: float = 0.0

    def __post_init__(self) -> None:
        if self.cap_usd <= 0:
            raise ValueError("cap must be positive")
        if self.spent_usd < 0:
            raise ValueError("spent must be non-negative")

    def charge(self, usd: float) -> Dict[str, Any]:
        if usd < 0:
            raise ValueError("charge must be non-negative")
        self.spent_usd = round(self.spent_usd + usd, 8)
        stopped = self.spent_usd >= self.cap_usd
        return {"state": "STOPPED" if stopped else "OPEN",
                "spent_usd": self.spent_usd, "cap_usd": self.cap_usd,
                "ratio": round(self.spent_usd / self.cap_usd, 4)}
