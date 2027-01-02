"""Deterministic decision backend (Part 34).

Applies declared rules in priority order and returns the first match with the
rule id. No match returns `defer` with the reason, never an implicit accept.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List


class DeterministicBackend:
    name = "deterministic"

    def __init__(self, rules: List[Dict[str, Any]] | None = None):
        self.rules = list(rules or [])

    def decide(self, question: Dict[str, Any]) -> Dict[str, Any]:
        for rule in sorted(self.rules, key=lambda row: -int(row.get("priority", 0))):
            try:
                matched = bool(rule["when"](question))
            except Exception as exc:
                return {"verdict": "defer", "rule": rule.get("id"),
                        "reason": "rule raised: %s" % type(exc).__name__}
            if matched:
                return {"verdict": rule["then"], "rule": rule.get("id"),
                        "reason": rule.get("reason", "")}
        return {"verdict": "defer", "rule": None,
                "reason": "no rule matched"}
