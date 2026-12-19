"""Mandatory proof gate (Part 22).

A claim cannot pass without a proof artifact, and an empty proof is not proof.
The gate returns cannot_determine rather than pass when nothing was supplied.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def check(artifacts: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    rows = [dict(row) for row in artifacts]
    if not rows:
        return {"verdict": "cannot_determine", "reason": "no proof artifact"}
    discharged = [row for row in rows if row.get("discharged")]
    return {"verdict": "proved" if len(discharged) == len(rows) else "open",
            "artifacts": len(rows), "open": len(rows) - len(discharged)}
