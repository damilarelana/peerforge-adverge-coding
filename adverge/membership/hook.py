"""Membership hook (Part 283).

Runs an admission callback and reports its outcome. A hook that raises rejects
the candidate rather than crashing the admission flow.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Mapping


def invoke(hook: Callable[[Mapping[str, Any]], bool], candidate: Mapping[str, Any]) -> Dict[str, Any]:
    if not callable(hook):
        raise ValueError("hook must be callable")
    try:
        return {"admitted": bool(hook(candidate)), "error": ""}
    except Exception as exc:
        return {"admitted": False, "error": "%s: %s" % (type(exc).__name__, exc)}
