"""Fork selection (Part 325).

Chooses the fork to continue from scored candidates. A tie is broken by id, and
the reason is reported so the choice can be audited.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def select(candidates: Iterable[Dict[str, Any]], *, minimum_score: float = 0.0) -> Dict[str, Any]:
    rows = [dict(row) for row in candidates if float(row.get("score", 0.0)) >= minimum_score]
    if not rows:
        return {"chosen": None, "reason": "no candidate cleared the floor"}
    rows.sort(key=lambda row: (-float(row["score"]), str(row["id"])))
    return {"chosen": rows[0]["id"], "score": rows[0]["score"],
            "reason": "highest score", "ranked": rows}
