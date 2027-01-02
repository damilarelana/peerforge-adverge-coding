"""Context-aware referee (Part 26, Part 34).

Filters objections against the task's declared constraints: an objection about a
feature the task did not ask for is out of scope, and the report says why it
was dropped. In-scope high objections always block.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Sequence


def _mentions(row: Mapping[str, Any], constraints: Sequence[str]) -> bool:
    text = ("%s %s" % (row.get("problem", ""), row.get("evidence", ""))).lower()
    return any(str(constraint).lower() in text for constraint in constraints)


def referee(objections: Iterable[Mapping[str, Any]], *,
            in_scope: Sequence[str]) -> Dict[str, Any]:
    scope = [str(item) for item in in_scope if str(item).strip()]
    kept: List[Dict[str, Any]] = []
    dropped: List[Dict[str, Any]] = []
    for row in objections:
        entry = dict(row)
        if scope and not _mentions(entry, scope):
            entry["reason"] = "outside declared scope: %s" % ", ".join(scope)
            dropped.append(entry)
            continue
        kept.append(entry)
    blocking = [row for row in kept if str(row.get("severity")) == "high"]
    return {"in_scope": scope, "kept": kept, "dropped": dropped,
            "blocking": blocking, "verdict": "reject" if blocking else "approve"}
