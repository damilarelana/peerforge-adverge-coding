"""Focus correction feedback (Part 325, Part 343).

A correction that is always ignored is not a correction. This records whether
nudges/redirects were accepted and reports an effectiveness rate; the RSI loop
may use it, but it is never treated as a success on its own.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

OUTCOMES = ("accepted", "ignored", "failed")


@dataclass
class FocusFeedback:
    records: List[Dict[str, Any]] = field(default_factory=list)

    def record(self, level: str, outcome: str, *, note: str = "") -> Dict[str, Any]:
        if outcome not in OUTCOMES:
            raise ValueError("unknown outcome: %s" % outcome)
        if level not in ("nudge", "redirect", "pause"):
            raise ValueError("unknown level: %s" % level)
        row = {"level": level, "outcome": outcome, "note": note[:200]}
        self.records.append(row)
        return row

    def effectiveness(self) -> Dict[str, Any]:
        total = len(self.records)
        accepted = sum(1 for row in self.records if row["outcome"] == "accepted")
        by_level: Dict[str, Dict[str, int]] = {}
        for row in self.records:
            bucket = by_level.setdefault(row["level"], {"accepted": 0, "total": 0})
            bucket["total"] += 1
            if row["outcome"] == "accepted":
                bucket["accepted"] += 1
        return {"total": total, "accepted": accepted,
                "rate": round(accepted / total, 4) if total else 0.0,
                "by_level": by_level}

    def recommendation(self, *, minimum: float = 0.5) -> str:
        report = self.effectiveness()
        if report["total"] == 0:
            return "collect"
        if report["rate"] >= minimum:
            return "keep"
        return "recalibrate"