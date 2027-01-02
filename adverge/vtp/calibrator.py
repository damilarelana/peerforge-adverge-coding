"""VTP calibration (Part 325).

Calibrates expectations against observed outcomes: an expectation that always
passes without evidence is flagged as too weak, and one that always fails as
too strict.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def calibrate(observations: Iterable[Mapping[str, Any]], *,
              minimum: int = 3) -> Dict[str, Any]:
    if minimum < 1:
        raise ValueError("minimum must be >= 1")
    counts: Dict[str, list] = {}
    for row in observations:
        key = str(row.get("expectation", ""))
        counts.setdefault(key, []).append(bool(row.get("passed")))
    weak, strict = [], []
    for key, values in sorted(counts.items()):
        if len(values) < minimum:
            continue
        if all(values):
            weak.append(key)
        elif not any(values):
            strict.append(key)
    return {"expectations": len(counts), "weak": weak, "strict": strict,
            "ok": not weak and not strict}
