"""Budgeted memory selection (Part 122).

Chooses items under a byte budget by value density. Items that do not fit are
reported, and the report never claims a fit it did not achieve.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List


@dataclass(frozen=True)
class Item:
    id: str
    size_bytes: int
    value: float

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("item id is required")
        if self.size_bytes <= 0:
            raise ValueError("size_bytes must be positive")
        if self.value < 0:
            raise ValueError("value must be non-negative")


def select(items: Iterable[Item], *, budget_bytes: int) -> Dict[str, Any]:
    if budget_bytes < 0:
        raise ValueError("budget must be non-negative")
    ranked = sorted(items, key=lambda item: (-(item.value / item.size_bytes), item.id))
    chosen: List[str] = []
    spent = 0
    skipped: List[Dict[str, str]] = []
    for item in ranked:
        if spent + item.size_bytes <= budget_bytes:
            chosen.append(item.id)
            spent += item.size_bytes
        else:
            skipped.append({"id": item.id, "reason": "does not fit"})
    return {"chosen": chosen, "skipped": skipped, "spent_bytes": spent,
            "budget_bytes": budget_bytes,
            "utilised": round(spent / budget_bytes, 4) if budget_bytes else 0.0}
