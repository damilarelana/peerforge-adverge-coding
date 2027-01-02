"""Stage aggregation (Part 9.2).

Aggregates per-round stage results into a run verdict. A run is complete only
when every stage of every round reported; a missing stage is reported by round.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping

STAGES = ("generate", "critique", "revise", "verify")


def aggregate(rounds: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = list(rounds)
    problems: List[Dict[str, Any]] = []
    for index, row in enumerate(rows, start=1):
        present = {str(stage) for stage in row.get("stages", [])}
        missing = [stage for stage in STAGES if stage not in present]
        if missing:
            problems.append({"round": index, "missing": missing})
    verified = [row for row in rows if row.get("verification_ok")]
    return {"rounds": len(rows), "problems": problems,
            "verified_rounds": len(verified),
            "ok": bool(rows) and not problems and bool(verified)}
