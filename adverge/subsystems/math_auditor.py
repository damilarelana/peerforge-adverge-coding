"""Numeric claim audit (Part 209, Part 63).

Extracts arithmetic statements from prose and recomputes them. A statement is
only audited when it is a simple `a op b = c` form; anything else is reported as
uncheckable rather than assumed correct.
"""
from __future__ import annotations

import ast
import operator
import re
from dataclasses import dataclass
from typing import Any, Dict, List

OPS = {ast.Add: operator.add, ast.Sub: operator.sub,
       ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.Pow: operator.pow, ast.Mod: operator.mod}
EQUATION = re.compile(r"(-?\d+(?:\.\d+)?)\s*([+\-*/%^])\s*(-?\d+(?:\.\d+)?)"
                      r"\s*=\s*(-?\d+(?:\.\d+)?)")


@dataclass(frozen=True)
class Finding:
    statement: str
    expected: float
    stated: float
    ok: bool

    def as_dict(self) -> Dict[str, Any]:
        return {"statement": self.statement, "expected": self.expected,
                "stated": self.stated, "ok": self.ok}


def _evaluate(left: float, op: str, right: float) -> float:
    if op == "^":
        return float(left ** right)
    if op == "%":
        return float(left % right)
    return float(OPS[{
        "+": ast.Add, "-": ast.Sub, "*": ast.Mult, "/": ast.Div}[op]](left, right))


def audit(text: str, *, tolerance: float = 1e-6) -> Dict[str, Any]:
    findings: List[Finding] = []
    for match in EQUATION.finditer(text or ""):
        left, op, right, stated = match.groups()
        try:
            expected = _evaluate(float(left), op, float(right))
        except (ZeroDivisionError, ValueError, OverflowError):
            findings.append(Finding(match.group(0), float("nan"), float(stated), False))
            continue
        ok = abs(expected - float(stated)) <= tolerance
        findings.append(Finding(match.group(0), expected, float(stated), ok))
    return {"equations": len(findings),
            "findings": [finding.as_dict() for finding in findings],
            "ok": all(finding.ok for finding in findings),
            "unchecked": _has_numbers_without_equation(text)}


def _has_numbers_without_equation(text: str) -> bool:
    return bool(re.search(r"\d", text or "")) and not EQUATION.search(text or "")
