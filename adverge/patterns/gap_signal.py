"""Gap signals (Part 49).

Reports a pattern gap when a requested kind has no pattern. The signal names the
kind and the query, so a gap is actionable rather than silent.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def signal(kind: str, patterns: Iterable[Dict[str, Any]], *, query: str = "") -> Dict[str, Any]:
    if not kind.strip():
        raise ValueError("kind is required")
    matches = [row for row in patterns if str(row.get("kind")) == kind]
    return {"kind": kind, "query": query, "matches": len(matches),
            "gap": not matches, "message": ("" if matches else
                                            "no pattern for %s" % kind)}
