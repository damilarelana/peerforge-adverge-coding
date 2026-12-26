"""Performance limits (Part 131).

Checks a requested amount against a declared limit. Exceeding the limit is
refused with the numbers.
"""
from __future__ import annotations

from typing import Any, Dict


def check(amount: float, *, limit: float) -> Dict[str, Any]:
    if amount < 0 or limit <= 0:
        raise ValueError("amount must be non-negative and limit positive")
    return {"allowed": amount <= limit, "amount": amount, "limit": limit,
            "remaining": round(limit - amount, 6)}
