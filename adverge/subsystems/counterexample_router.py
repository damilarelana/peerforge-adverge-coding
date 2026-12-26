"""Counterexample routing (Part 57).

Cases are grouped by the kind of boundary they probe, and each group can have
its own validator. An unrouted case goes to the default validator; it is never
dropped because no group matched.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, List, Mapping

KINDS = ("empty", "boundary", "encoding", "size", "general")


def classify(case: Mapping[str, Any]) -> str:
    value = case.get("value")
    if isinstance(value, (str, list, dict, tuple, set)) and len(value) == 0:
        return "empty"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return "boundary"
    if isinstance(value, str):
        if any(ord(character) > 127 for character in value):
            return "encoding"
        if len(value) > 500:
            return "size"
    return "general"


def route(cases: Iterable[Mapping[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    groups: Dict[str, List[Dict[str, Any]]] = {kind: [] for kind in KINDS}
    for case in cases:
        groups[classify(case)].append(dict(case))
    return {kind: rows for kind, rows in groups.items() if rows}


class CounterexampleRouter:
    def __init__(self, validators: Mapping[str, Callable] | None = None):
        self.validators = dict(validators or {})

    def register(self, kind: str, validator: Callable) -> None:
        if kind not in KINDS:
            raise ValueError("unknown counterexample kind: %s" % kind)
        self.validators[kind] = validator

    def dispatch(self, cases: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
        groups = route(cases)
        results: List[Dict[str, Any]] = []
        unrouted: List[str] = []
        for kind, rows in groups.items():
            validator = self.validators.get(kind) or self.validators.get("general")
            if validator is None:
                unrouted.append(kind)
                continue
            for row in rows:
                results.append({"kind": kind, "case": row,
                                "result": validator(row)})
        return {"groups": {kind: len(rows) for kind, rows in groups.items()},
                "routed": len(results), "unrouted": unrouted,
                "results": results}