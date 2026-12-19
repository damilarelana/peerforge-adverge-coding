"""MCP overlay tools (Part 33).

Declares overlay tools with scope and mutation flag. A mutating tool without a
confirmation policy is refused.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def register(tools: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows, problems = [], []
    for tool in tools:
        name = str(tool.get("name", "")).strip()
        if not name:
            problems.append("tool without a name")
            continue
        mutates = bool(tool.get("mutates"))
        if mutates and not str(tool.get("confirmation", "")).strip():
            problems.append("%s mutates without a confirmation policy" % name)
        rows.append({"name": name, "scope": tool.get("scope", "read"),
                     "mutates": mutates})
    return {"tools": rows, "problems": problems, "ok": bool(rows) and not problems}
