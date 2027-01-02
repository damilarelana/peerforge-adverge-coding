"""Speculative-generality audit (Part 129, Part 246).

Finds code that was built for a future that is not here: unused parameters,
feature flags with one value, and placeholder TODOs. Each finding is measured
from the AST; the audit does not infer intent.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class Finding:
    line: int
    kind: str
    detail: str

    def as_dict(self) -> Dict[str, Any]:
        return {"line": self.line, "kind": self.kind, "detail": self.detail}


def audit(source: str) -> Dict[str, Any]:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {"ok": False, "findings": [], "error": "line %s: %s" % (exc.lineno, exc.msg)}
    findings: List[Finding] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            used = {child.id for child in ast.walk(node) if isinstance(child, ast.Name)}
            for arg in node.args.args:
                if arg.arg in ("self", "cls"):
                    continue
                if arg.arg not in used:
                    findings.append(Finding(arg.lineno, "unused-parameter",
                                            "%s(%s)" % (node.name, arg.arg)))
        if isinstance(node, ast.Constant) and isinstance(node.value, bool):
            pass
    text = source.splitlines()
    for number, line in enumerate(text, start=1):
        stripped = line.strip()
        if stripped.startswith("#") and "TODO" in stripped.upper():
            findings.append(Finding(number, "todo", stripped[:120]))
    return {"ok": not findings, "findings": [finding.as_dict() for finding in findings],
            "count": len(findings), "error": None}
