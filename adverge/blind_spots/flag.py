"""Gap flags (Part 202).

Raises a flag when a new gap is observed, and refuses a duplicate flag for the
same id so a review queue does not fill with repeats.
"""
from __future__ import annotations

from typing import Any, Dict, List

_SEEN: List[str] = []


def raise_flag(gap_id: str, *, severity: str = "medium") -> Dict[str, Any]:
    if not gap_id.strip():
        raise ValueError("gap id is required")
    if severity not in ("low", "medium", "high"):
        raise ValueError("unknown severity: %s" % severity)
    if gap_id in _SEEN:
        return {"raised": False, "reason": "already flagged", "id": gap_id}
    _SEEN.append(gap_id)
    return {"raised": True, "id": gap_id, "severity": severity}


def reset() -> None:
    _SEEN.clear()
