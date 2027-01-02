"""Trust calibration (Part 30).

Maps observed accuracy to a trust level with explicit bands. A band with too few
samples is `unproven`, not trusted.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def calibrate(observations: Iterable[Mapping[str, Any]], *,
              minimum: int = 5) -> Dict[str, Any]:
    rows = [bool(row.get("correct")) for row in observations]
    if len(rows) < minimum:
        return {"samples": len(rows), "level": "unproven", "accuracy": None}
    accuracy = sum(1 for row in rows if row) / len(rows)
    level = "high" if accuracy >= 0.9 else "medium" if accuracy >= 0.7 else "low"
    return {"samples": len(rows), "level": level, "accuracy": round(accuracy, 4)}
