"""JEV calibration (Part 34).

Compares predicted values with observed outcomes and reports mean error. Fewer
than the required samples is `insufficient`.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def calibrate(pairs: Iterable[Mapping[str, Any]], *, minimum: int = 3) -> Dict[str, Any]:
    rows = [(float(row.get("predicted", 0.0)), float(row.get("observed", 0.0)))
            for row in pairs]
    if len(rows) < minimum:
        return {"samples": len(rows), "state": "insufficient", "error": None}
    error = sum(abs(pred - obs) for pred, obs in rows) / len(rows)
    return {"samples": len(rows), "state": "calibrated" if error <= 0.1 else "drifting",
            "error": round(error, 4)}
