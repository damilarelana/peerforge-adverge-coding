"""Maintainability index, advisory only (Part 132).

    MI = 171 - 5.2 ln(V) - 0.23 CC - 16.2 ln(LOC)   (clamped to 0..100)

V is an approximation of Halstead volume from token counts; CC is the cyclomatic
complexity from radon when it is installed, otherwise a branch count from the
AST. The score is advisory: no gate fails on it, and the report names the
approximation so a reader knows what the number is worth.
"""
from __future__ import annotations

import ast
import math
import shutil
import subprocess
import sys
from dataclasses import dataclass
from typing import Any, Dict, Optional

ADVISORY = True


@dataclass(frozen=True)
class Maintainability:
    score: float
    volume: float
    complexity: float
    loc: int
    grade: str
    advisory: bool = ADVISORY

    def as_dict(self) -> Dict[str, Any]:
        return {"score": self.score, "volume": self.volume,
                "complexity": self.complexity, "loc": self.loc,
                "grade": self.grade, "advisory": self.advisory}


def _volume(source: str) -> float:
    try:
        import tokenize
        from io import StringIO
        operators = 0
        operands = 0
        for token in tokenize.generate_tokens(StringIO(source).readline):
            if token.type == tokenize.OP:
                operators += 1
            elif token.type in (tokenize.NAME, tokenize.NUMBER, tokenize.STRING):
                operands += 1
        vocabulary = max(1, operators + operands)
        length = operators + operands
        return float(length * math.log2(vocabulary)) if length else 0.0
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return 0.0


def _complexity(source: str) -> float:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return 1.0
    branches = 1
    for node in ast.walk(tree):
        if isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try,
                             ast.BoolOp, ast.IfExp, ast.comprehension,
                             ast.ExceptHandler)):
            branches += 1
    return float(branches)


def index(source: str) -> Maintainability:
    loc = sum(1 for line in source.splitlines() if line.strip())
    volume = _volume(source)
    complexity = _complexity(source)
    if loc == 0:
        return Maintainability(100.0, 0.0, 1.0, 0, "A")
    raw = 171.0 - 5.2 * math.log(max(volume, 1.0)) - 0.23 * complexity \
        - 16.2 * math.log(max(loc, 1))
    score = round(max(0.0, min(100.0, raw * 100.0 / 171.0)), 2)
    grade = "A" if score >= 80 else "B" if score >= 65 else "C" if score >= 50 else "D"
    return Maintainability(score, round(volume, 3), complexity, loc, grade)


def radon_complexity(source: str) -> Optional[float]:
    """Use radon when available; a missing tool returns None, never a guess."""
    if shutil.which("radon") is None:
        return None
    try:
        proc = subprocess.run([sys.executable, "-m", "radon", "cc", "-s", "-"],
                              input=source, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    values = []
    for line in proc.stdout.splitlines():
        if "(" in line and ")" in line:
            try:
                values.append(float(line.split("(")[1].split(")")[0]))
            except (IndexError, ValueError):
                continue
    return max(values) if values else None


def report(source: str) -> Dict[str, Any]:
    row = index(source).as_dict()
    row["radon_complexity"] = radon_complexity(source)
    row["note"] = ("advisory: the score approximates Halstead volume from token "
                   "counts and never blocks a run")
    return row
