"""Pattern federation (Part 49).

Merges catalogues from several sources and marks precedence. The same id from two
sources is a conflict; it is not resolved by last-write-wins silently.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping


def federate(catalogues: Mapping[str, Iterable[Dict[str, Any]]]) -> Dict[str, Any]:
    merged: Dict[str, Dict[str, Any]] = {}
    conflicts: List[Dict[str, str]] = []
    for source, patterns in sorted(catalogues.items()):
        for pattern in patterns:
            ident = str(pattern.get("id", "")).strip()
            if not ident:
                continue
            if ident in merged:
                conflicts.append({"id": ident, "first": merged[ident]["source"],
                                  "second": source})
                continue
            merged[ident] = {**dict(pattern), "source": source}
    return {"patterns": merged, "count": len(merged),
            "conflicts": conflicts, "ok": not conflicts}
