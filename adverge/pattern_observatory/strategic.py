"""Strategic pattern view (Part 227).

Groups patterns by kind and reports which kind dominates. A kind with no rows is
absent, not zero.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def view(rows: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    groups: Dict[str, int] = {}
    for row in rows:
        kind = str(row.get("kind", "unknown"))
        groups[kind] = groups.get(kind, 0) + int(row.get("count", 0))
    if not groups:
        return {"kinds": {}, "dominant": None}
    ranked = sorted(groups.items(), key=lambda row: (-row[1], row[0]))
    return {"kinds": dict(sorted(groups.items())), "dominant": ranked[0][0],
            "share": round(ranked[0][1] / sum(groups.values()), 4)}
