"""TIRX cost bridge (Part 251).

Charges each tool call to a named budget. A call that would exceed the budget is
refused before it runs, and the refusal names the remaining amount.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class CostBridge:
    cap_usd: float
    spent_usd: float = 0.0

    def __post_init__(self) -> None:
        if self.cap_usd <= 0:
            raise ValueError("cap must be positive")
        if self.spent_usd < 0:
            raise ValueError("spent must be non-negative")

    def reserve(self, tool: str, cost_usd: float) -> Dict[str, Any]:
        if cost_usd < 0:
            raise ValueError("cost must be non-negative")
        remaining = round(self.cap_usd - self.spent_usd, 8)
        if cost_usd > remaining:
            return {"ok": False, "tool": tool, "cost": cost_usd,
                    "remaining": remaining, "reason": "budget exceeded"}
        self.spent_usd = round(self.spent_usd + cost_usd, 8)
        return {"ok": True, "tool": tool, "cost": cost_usd,
                "remaining": round(self.cap_usd - self.spent_usd, 8)}
