"""Paper grounding (Part 63).

Checks that a paper claim cites a source with a locator. An uncited claim is
listed; it is never marked grounded.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def audit(claims: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    rows = [dict(claim) for claim in claims]
    ungrounded = [row.get("id") for row in rows
                  if not str(row.get("source", "")).strip()
                  or not str(row.get("locator", "")).strip()]
    return {"claims": len(rows), "ungrounded": ungrounded,
            "ok": bool(rows) and not ungrounded}
