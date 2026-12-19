"""Local credit tracker (Part 215).

Tracks credit spend against a cap and reports the remaining amount. A charge
beyond the cap is refused, not overdrawn.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict


@dataclass
class CreditTracker:
    cap: float
    spent: float = 0.0

    def __post_init__(self) -> None:
        if self.cap <= 0:
            raise ValueError("cap must be positive")
        if self.spent < 0:
            raise ValueError("spent must be non-negative")

    def charge(self, amount: float) -> Dict[str, Any]:
        if amount < 0:
            raise ValueError("amount must be non-negative")
        if self.spent + amount > self.cap:
            return {"ok": False, "reason": "cap exceeded",
                    "remaining": round(self.cap - self.spent, 6)}
        self.spent = round(self.spent + amount, 6)
        return {"ok": True, "remaining": round(self.cap - self.spent, 6)}
