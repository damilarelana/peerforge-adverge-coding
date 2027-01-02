"""Counterexample generators (Part 57).

Counterexamples are derived from the parameter list, not from the
implementation: boundary numbers, empty and oversized strings, empty
collections, and non-ASCII input. Generation is deterministic so the same draft
is probed with the same cases.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping

NUMERIC_EDGES = [0, -1, 1, 2, 10 ** 9]
STRING_EDGES = ["", " ", "a" * 1000, "üñï"]
COLLECTION_EDGES = [[], [0], [0, -1]]


def _edges_for(type_name: str) -> List[Any]:
    type_name = (type_name or "").lower()
    if type_name in ("int", "integer", "float", "number"):
        return list(NUMERIC_EDGES)
    if type_name in ("str", "string", "text"):
        return list(STRING_EDGES)
    if type_name in ("list", "array", "tuple", "set", "dict", "mapping"):
        return list(COLLECTION_EDGES)
    return [None, 0, ""]


def generate(parameters: Iterable[Mapping[str, Any]], *,
             limit: int = 12) -> List[Dict[str, Any]]:
    """One parameter varies per case; the rest take a benign default."""
    params = list(parameters)
    if limit < 1:
        raise ValueError("limit must be >= 1")
    defaults: Dict[str, Any] = {}
    for parameter in params:
        name = str(parameter.get("name", ""))
        if not name:
            raise ValueError("parameter without a name")
        defaults[name] = parameter.get("default", 0)
    cases: List[Dict[str, Any]] = []
    for parameter in params:
        name = str(parameter["name"])
        for value in _edges_for(str(parameter.get("type", ""))):
            if len(cases) >= limit:
                return cases
            args = dict(defaults)
            args[name] = value
            cases.append({"args": args, "focus": name, "value": value,
                          "reason": "boundary for %s" % name})
    return cases


def from_signature(names: Iterable[str], *, limit: int = 12) -> List[Dict[str, Any]]:
    """Heuristic type guess when no annotations are available."""
    params = []
    for name in names:
        lowered = str(name).lower()
        if any(token in lowered for token in ("count", "num", "size", "n", "index")):
            kind = "int"
        elif any(token in lowered for token in ("items", "list", "rows", "values")):
            kind = "list"
        else:
            kind = "str"
        params.append({"name": str(name), "type": kind, "default": 0 if kind == "int" else ("" if kind == "str" else [])})
    return generate(params, limit=limit)