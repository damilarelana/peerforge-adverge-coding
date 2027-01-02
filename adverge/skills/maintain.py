"""Skill maintenance (Part 45).

Updates a skill's observed success and retires it when it falls below the floor
over enough samples. Too few samples keeps the current state.
"""
from __future__ import annotations

from typing import Any, Dict, List


class Maintainer:
    def __init__(self, *, floor: float = 0.5, minimum: int = 3):
        if not 0.0 <= floor <= 1.0 or minimum < 1:
            raise ValueError("invalid floor or minimum")
        self.floor = floor
        self.minimum = minimum
        self._outcomes: Dict[str, List[bool]] = {}

    def record(self, name: str, *, success: bool) -> Dict[str, Any]:
        if not name.strip():
            raise ValueError("skill name is required")
        rows = self._outcomes.setdefault(name, [])
        rows.append(bool(success))
        if len(rows) < self.minimum:
            return {"state": "unproven", "samples": len(rows)}
        rate = sum(1 for row in rows if row) / len(rows)
        return {"state": "active" if rate >= self.floor else "retired",
                "samples": len(rows), "rate": round(rate, 4)}
