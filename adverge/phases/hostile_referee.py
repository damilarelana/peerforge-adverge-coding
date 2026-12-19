"""Hostile referee (Part 26).

The referee is adversarial by construction: it looks for the strongest reason to
reject and reports it. Approval requires an explicit verification pass and no
unresolved high objection; silence is not approval.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping

HIGH = "high"


def judge(draft_meta: Mapping[str, Any],
          objections: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = [dict(row) for row in objections]
    blockers: List[Dict[str, Any]] = []
    if not draft_meta.get("verification"):
        blockers.append({"problem": "no verification run", "severity": HIGH})
    elif not draft_meta["verification"].get("ok"):
        blockers.append({"problem": "verification did not pass", "severity": HIGH})
    high = [row for row in rows if str(row.get("severity")) == HIGH]
    blockers.extend(high)
    if not draft_meta.get("drafts"):
        blockers.append({"problem": "no draft", "severity": HIGH})
    return {"verdict": "reject" if blockers else "approve",
            "blockers": blockers, "objections": len(rows),
            "reason": (blockers[0]["problem"] if blockers else
                       "no high objection and verification passed")}


def strongest(objections: Iterable[Mapping[str, Any]]) -> Any:
    rank = {"high": 3, "medium": 2, "low": 1}
    rows = sorted(objections, key=lambda row: -rank.get(str(row.get("severity")), 0))
    return rows[0] if rows else None
