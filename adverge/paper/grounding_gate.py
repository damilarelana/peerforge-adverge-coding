"""Grounding gate (Part 63).

Refuses a paper claim that is not traceable to a verifiable source. A claim with
no locator fails the gate; it is not accepted as "probably fine".
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def gate(claims: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = [dict(claim) for claim in claims]
    ungrounded = [str(claim.get("claim_id")) for claim in rows
                  if not str(claim.get("locator", "")).strip()]
    return {"claims": len(rows), "ungrounded": ungrounded,
            "ok": bool(rows) and not ungrounded}
