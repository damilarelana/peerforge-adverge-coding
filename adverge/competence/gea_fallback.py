"""Group-experience fallback (Part 49).

Uses group experience only when the task's own evidence is insufficient. The
fallback is labelled, so a reader can tell a local result from a borrowed one.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def resolve(*, local: Iterable[Mapping[str, Any]],
            group: Iterable[Mapping[str, Any]], minimum: int = 1) -> Dict[str, Any]:
    local_rows = [dict(row) for row in local]
    if len(local_rows) >= max(1, minimum):
        return {"source": "local", "evidence": local_rows, "borrowed": False}
    group_rows = [dict(row) for row in group]
    if group_rows:
        return {"source": "group", "evidence": group_rows, "borrowed": True}
    return {"source": "none", "evidence": [], "borrowed": False}
