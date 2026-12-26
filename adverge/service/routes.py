"""Service route table (Part 347).

Declares the HTTP routes the service exposes and checks a path against them. An
unknown path is 404, never a default handler.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Sequence


def check(method: str, path: str, *, routes: Iterable[Sequence[str]]) -> Dict[str, Any]:
    for route in routes:
        verbs, pattern = route[0], route[1]
        if method.upper() in str(verbs).split("|") and _matches(pattern, path):
            return {"matched": True, "route": pattern}
    return {"matched": False, "status": 404, "path": path}


def _matches(pattern: str, path: str) -> bool:
    left, right = pattern.split("/"), path.split("/")
    if len(left) != len(right):
        return False
    return all(part == other or part.startswith("{")
               for part, other in zip(left, right))
