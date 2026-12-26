"""Tool policy (Part 137).

Allow/deny tool names with an explicit default. An unknown tool follows the
default, which is deny unless stated otherwise.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def decide(tool: str, *, allow: Iterable[str] = (), deny: Iterable[str] = ()) -> Dict[str, Any]:
    allowed, denied = {str(item) for item in allow}, {str(item) for item in deny}
    if tool in denied:
        return {"allowed": False, "reason": "explicitly denied"}
    if tool in allowed:
        return {"allowed": True, "reason": "explicitly allowed"}
    return {"allowed": False, "reason": "not listed; default deny"}
