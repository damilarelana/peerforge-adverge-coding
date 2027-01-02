"""Any-type detector (Part 251, mypy --strict support).

``Any`` is contagious: one untyped parameter makes its callers untyped. This
detector walks a module's AST and reports where ``Any`` can enter a signature, so
a draft fails before mypy has to explain why.

It reports; it does not rewrite. Suggestions are text for a reviser, never a
silent edit of the draft under verification.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Dict, List, Optional, Set

ANY_NAMES: Set[str] = {"Any", "typing.Any"}


@dataclass(frozen=True)
class Finding:
    line: int
    symbol: str
    problem: str
    suggestion: str

    def as_dict(self) -> Dict[str, object]:
        return {"line": self.line, "symbol": self.symbol,
                "problem": self.problem, "suggestion": self.suggestion}


def _is_any(node: Optional[ast.AST]) -> bool:
    if node is None:
        return True  # an unannotated parameter is implicitly Any
    for child in ast.walk(node):
        if isinstance(child, ast.Name) and child.id == "Any":
            return True
        if isinstance(child, ast.Attribute) and child.attr == "Any":
            return True
        if isinstance(child, ast.Constant) and child.value == "Any":
            return True
    return False


def walk_annotations(source: str) -> List[Finding]:
    """Report unannotated parameters and Any-typed signatures in ``source``."""
    tree = ast.parse(source)
    findings: List[Finding] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        args = list(getattr(node.args, "posonlyargs", []))
        args += list(node.args.args) + list(node.args.kwonlyargs)
        for arg in args:
            if arg.arg in ("self", "cls"):
                continue
            if _is_any(arg.annotation):
                reason = ("parameter %s is unannotated" % arg.arg
                          if arg.annotation is None
                          else "parameter %s is typed Any" % arg.arg)
                findings.append(Finding(
                    node.lineno, "%s.%s" % (node.name, arg.arg), reason,
                    "annotate with the concrete type, or object if generic"))
        if node.returns is None:
            findings.append(Finding(node.lineno, node.name,
                                    "return is unannotated",
                                    "annotate the return, including -> None"))
        elif _is_any(node.returns):
            findings.append(Finding(
                node.lineno, node.name, "return is typed Any",
                "name the concrete type, or use object for a pass-through"))
    findings.sort(key=lambda row: (row.line, row.symbol))
    return findings


def typed_ratio(source: str) -> float:
    """Share of functions with no Any finding in their signature, in [0, 1]."""
    tree = ast.parse(source)
    functions = [node for node in ast.walk(tree)
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
    if not functions:
        return 0.0
    flagged = {finding.line for finding in walk_annotations(source)}
    clean = sum(1 for node in functions if node.lineno not in flagged)
    return round(clean / len(functions), 4)
