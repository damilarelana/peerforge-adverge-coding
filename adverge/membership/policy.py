"""Membership policy (Part 283).

States the rules for joining, and refuses a policy with no rules. A rule is a
named predicate; evaluation reports which rule matched.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Mapping


class Policy:
    def __init__(self, rules: List[Dict[str, Any]] | None = None):
        self.rules = list(rules or [])

    def evaluate(self, candidate: Mapping[str, Any]) -> Dict[str, Any]:
        if not self.rules:
            return {"admitted": False, "reason": "no membership policy declared"}
        for rule in self.rules:
            if bool(rule["when"](candidate)):
                return {"admitted": bool(rule.get("admit", True)),
                        "rule": rule.get("id"), "reason": rule.get("reason", "")}
        return {"admitted": False, "reason": "no rule matched"}
