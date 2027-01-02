"""Local decision rules (Part 34, Part 236).

Evaluates ordered rules and returns the first match, with the rule id that fired.
No match returns `None` and the caller's default applies; rules are not silently
reordered and a malformed rule is refused at construction.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Mapping, Optional


@dataclass(frozen=True)
class Rule:
    id: str
    when: Callable[[Mapping[str, Any]], bool]
    then: str
    priority: int = 0

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.then.strip():
            raise ValueError("a rule needs an id and an outcome")
        if not callable(self.when):
            raise ValueError("when must be callable")


def decide(rules: List[Rule], facts: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    ordered = sorted(rules, key=lambda rule: (-rule.priority, rule.id))
    for rule in ordered:
        try:
            matched = bool(rule.when(facts))
        except Exception as exc:
            raise ValueError("rule %s failed: %s" % (rule.id, exc)) from exc
        if matched:
            return {"outcome": rule.then, "rule": rule.id,
                    "priority": rule.priority}
    return None


def decide_or(rules: List[Rule], facts: Mapping[str, Any], default: str) -> Dict[str, Any]:
    result = decide(rules, facts)
    if result is None:
        return {"outcome": default, "rule": None, "defaulted": True}
    result["defaulted"] = False
    return result
