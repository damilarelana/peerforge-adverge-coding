"""Fork-flush budget (Part 325).

Reserves budget per branch before work starts and refuses beyond the cap. The
reservation returns the remaining amount.
"""
from __future__ import annotations


def reserve(cap_usd: float, spent_usd: float, *, amount_usd: float) -> dict:
    if cap_usd <= 0:
        raise ValueError("cap must be positive")
    if spent_usd < 0 or amount_usd < 0:
        raise ValueError("amounts must be non-negative")
    remaining = round(cap_usd - spent_usd, 8)
    if amount_usd > remaining:
        return {"ok": False, "reason": "budget exceeded", "remaining": remaining}
    return {"ok": True, "remaining": round(remaining - amount_usd, 8)}
