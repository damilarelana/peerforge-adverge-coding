"""Pattern composition (Part 49).

Combines patterns into a plan and refuses a composition whose steps contradict
the same tag (e.g. two different layouts). The conflict is named.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def compose(patterns: Iterable[Dict[str, Any]], *, exclusive_tags: Iterable[str] = ()) -> Dict[str, Any]:
    rows = [dict(pattern) for pattern in patterns]
    exclusive = {str(tag).lower() for tag in exclusive_tags}
    seen: Dict[str, str] = {}
    conflicts: List[Dict[str, str]] = []
    for pattern in rows:
        tags = {str(tag).lower() for tag in pattern.get("tags", [])}
        for tag in sorted(tags & exclusive):
            if tag in seen:
                conflicts.append({"tag": tag, "first": seen[tag],
                                  "second": str(pattern.get("id"))})
            else:
                seen[tag] = str(pattern.get("id"))
    return {"steps": [pattern.get("id") for pattern in rows],
            "conflicts": conflicts, "ok": bool(rows) and not conflicts}
