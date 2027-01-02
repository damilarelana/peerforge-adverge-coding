"""Authorization policy engine (Part 206, default deny).

Rules are data: ``(action, resource, required_scope)`` with ``*`` wildcards.
Evaluation is ordered, first match wins, and anything unmatched is denied. An
engine that defaults to allow is a router with extra steps.
"""
from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatchcase
from typing import Any, Dict, Iterable, List, Optional


@dataclass(frozen=True)
class Rule:
    action: str
    resource: str
    required_scope: str = ""
    allow: bool = True

    def matches(self, action: str, resource: str) -> bool:
        return fnmatchcase(action, self.action) and fnmatchcase(resource, self.resource)


@dataclass(frozen=True)
class AuthzDecision:
    allowed: bool
    reason: str
    rule: Optional[Rule] = None


class PolicyEngine:
    def __init__(self, rules: Iterable[Rule] | None = None):
        self._rules: List[Rule] = list(rules or [])

    def add(self, rule: Rule) -> None:
        self._rules.append(rule)

    @classmethod
    def from_config(cls, rows: Iterable[Dict[str, Any]]) -> "PolicyEngine":
        return cls(Rule(action=row["action"], resource=row["resource"],
                        required_scope=row.get("required_scope", ""),
                        allow=bool(row.get("allow", True))) for row in rows)

    def evaluate(self, *, action: str, resource: str,
                 scopes: Iterable[str] = ()) -> AuthzDecision:
        scopes = set(scopes)
        for rule in self._rules:
            if not rule.matches(action, resource):
                continue
            if not rule.allow:
                return AuthzDecision(False, "explicit deny", rule)
            needed = rule.required_scope
            if needed and needed not in scopes and "*" not in scopes:
                return AuthzDecision(False, "missing scope %s" % needed, rule)
            return AuthzDecision(True, "allowed by rule", rule)
        return AuthzDecision(False, "default deny: no rule matched", None)


DEFAULT_RULES = (
    Rule("run.*", "task/*", "run"),
    Rule("ledger.read", "ledger/*", "read"),
    Rule("review.*", "review/*", "review"),
    Rule("config.write", "*", "admin"),
)


def default_engine() -> PolicyEngine:
    return PolicyEngine(DEFAULT_RULES)