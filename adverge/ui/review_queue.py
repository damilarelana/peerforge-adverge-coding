"""UI review queue (Part 347).

Formats review items for the surface: id, reason, state. A malformed item is
dropped with its problem listed, so a blank row never renders.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def rows(items: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    rendered, dropped = [], []
    for item in items:
        if not item.get("id") or not item.get("reason"):
            dropped.append({"item": dict(item), "problem": "missing id or reason"})
            continue
        rendered.append({"id": item["id"], "reason": item["reason"],
                         "state": item.get("state", "open")})
    return {"rows": rendered, "dropped": dropped, "count": len(rendered)}
