"""Configuration validation (Part 209-ADDENDUM, Part 6).

A config is validated against declared rules before a run reads a value from it.
A problem names the exact key path, the expected form, and what was found,
because "invalid config" is not an actionable message.

Validation reports every problem it can see in one pass. It does not stop at the
first error, and it does not repair anything.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Optional, Sequence, Tuple

MISSING = object()


@dataclass(frozen=True)
class Rule:
    """One declared constraint on one dotted key path."""
    path: str
    kind: str
    required: bool = True
    choices: Tuple[Any, ...] = ()
    minimum: Optional[float] = None
    maximum: Optional[float] = None


@dataclass(frozen=True)
class Problem:
    path: str
    problem: str
    expected: str = ""
    found: Any = None

    def as_dict(self) -> Dict[str, Any]:
        return {"path": self.path, "problem": self.problem,
                "expected": self.expected, "found": self.found}


def lookup(config: Mapping[str, Any], path: str) -> Any:
    """Resolve a dotted path; a missing key returns MISSING, never None."""
    current: Any = config
    for part in path.split("."):
        if not isinstance(current, Mapping) or part not in current:
            return MISSING
        current = current[part]
    return current


KINDS = {
    "str": lambda v: isinstance(v, str),
    "int": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "bool": lambda v: isinstance(v, bool),
    "mapping": lambda v: isinstance(v, Mapping),
    "list": lambda v: isinstance(v, (list, tuple)),
}


def _check(rule: Rule, value: Any) -> Optional[Problem]:
    if rule.kind not in KINDS:
        raise ValueError("unknown rule kind: %r" % rule.kind)
    if not KINDS[rule.kind](value):
        return Problem(rule.path, "wrong-type", rule.kind, value)
    if rule.choices and value not in rule.choices:
        return Problem(rule.path, "not-allowed", "|".join(map(str, rule.choices)), value)
    if rule.kind in ("int", "number"):
        if rule.minimum is not None and value < rule.minimum:
            return Problem(rule.path, "below-minimum", str(rule.minimum), value)
        if rule.maximum is not None and value > rule.maximum:
            return Problem(rule.path, "above-maximum", str(rule.maximum), value)
    if rule.kind in ("list",) and rule.minimum is not None and len(value) < rule.minimum:
        return Problem(rule.path, "below-minimum", str(rule.minimum), len(value))
    return None


def validate(config: Mapping[str, Any], rules: Sequence[Rule]) -> Dict[str, Any]:
    """Check every rule; report all problems in one pass."""
    problems = []
    for rule in rules:
        value = lookup(config, rule.path)
        if value is MISSING:
            if rule.required:
                problems.append(Problem(rule.path, "missing", rule.kind, None))
            continue
        found = _check(rule, value)
        if found is not None:
            problems.append(found)
    return {"ok": not problems, "problems": problems, "checked": len(tuple(rules))}
