"""Local credit tracker (Part 215).

Tracks local spend against a cap and refuses beyond it, reporting provenance so a
caller can tell it apart from a billing integration.
"""
from __future__ import annotations

from typing import Any, Dict


class CreditTracker:
    def __init__(self, cap: float = 10.0):
        if cap <= 0:
            raise ValueError("cap must be positive")
        self.cap = cap
        self.spent = 0.0

    def charge(self, amount: float) -> Dict[str, Any]:
        if amount < 0:
            raise ValueError("amount must be non-negative")
        if self.spent + amount > self.cap:
            return {"ok": False, "reason": "cap exceeded",
                    "remaining": round(self.cap - self.spent, 6),
                    "provenance": "local-tracker"}
        self.spent = round(self.spent + amount, 6)
        return {"ok": True, "remaining": round(self.cap - self.spent, 6),
                "provenance": "local-tracker"}
