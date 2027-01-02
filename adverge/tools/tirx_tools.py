"""TIRX tool descriptors (Part 251).

Declares the tool list TIRX may expose, with scope and whether it mutates. A
mutating tool must be marked; the registry refuses an unmarked mutation.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def descriptors(tools: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    rows = []
    problems = []
    for tool in tools:
        name = str(tool.get("name", "")).strip()
        if not name:
            problems.append({"problem": "tool without a name"})
            continue
        mutates = bool(tool.get("mutates", False))
        if mutates and not str(tool.get("confirmation", "")).strip():
            problems.append({"tool": name, "problem": "mutating tool needs a confirmation"})
        rows.append({"name": name, "scope": tool.get("scope", "read"),
                     "mutates": mutates})
    return {"tools": rows, "count": len(rows), "problems": problems,
            "ok": bool(rows) and not problems}
