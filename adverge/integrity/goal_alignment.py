"""Goal alignment (Part 22, Part 33).

Checks that the work performed still serves the goal: every claimed aid must map
to a goal clause, and a goal clause with no evidence is reported as unsupported.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Sequence


def check(goal_clauses: Sequence[str], evidence: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    clauses = [str(clause) for clause in goal_clauses if str(clause).strip()]
    rows = [dict(row) for row in evidence]
    covered: Dict[str, List[str]] = {clause: [] for clause in clauses}
    orphans: List[str] = []
    for row in rows:
        clause = str(row.get("clause", ""))
        if clause in covered:
            covered[clause].append(str(row.get("id", "?")))
        else:
            orphans.append(str(row.get("id", "?")))
    unsupported = sorted(clause for clause, ids in covered.items() if not ids)
    return {"clauses": len(clauses), "evidence": len(rows),
            "covered": covered, "unsupported": unsupported,
            "orphans": orphans,
            "ok": bool(clauses) and not unsupported and not orphans}
