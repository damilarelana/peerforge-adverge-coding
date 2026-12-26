"""Tool exposure policy (Part 251).

Decides which tools an agent may see. A tool is exposed only when its scope is
in the allowlist; an empty allowlist exposes nothing, and that is reported.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping


def exposed(tools: Iterable[Mapping[str, Any]], *,
            allow_scopes: Iterable[str]) -> Dict[str, Any]:
    scopes = {str(scope).lower() for scope in allow_scopes}
    rows = [dict(tool) for tool in tools]
    visible = [row for row in rows
               if str(row.get("scope", "default")).lower() in scopes]
    return {"tools": len(rows), "visible": visible,
            "count": len(visible), "hidden": len(rows) - len(visible),
            "empty_policy": not scopes}
