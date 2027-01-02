"""Test quality validator (Part 12.41 CONST-1, Part 129).

Detects tests that cannot fail: no assertions, assertions on constants, and
`assert True`. The validator reads the AST; a test it cannot parse is reported
as unparsable rather than passed.
"""
from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class Finding:
    test: str
    line: int
    kind: str
    detail: str

    def as_dict(self) -> Dict[str, Any]:
        return {"test": self.test, "line": self.line, "kind": self.kind,
                "detail": self.detail}


def _is_constant(node: ast.AST) -> bool:
    return isinstance(node, ast.Constant)


def _assertions(nodes: List[ast.AST]) -> List[ast.Assert]:
    return [node for node in nodes if isinstance(node, ast.Assert)]


def inspect_source(source: str) -> Dict[str, Any]:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {"ok": False, "findings": [], "tests": 0,
                "parse_error": "line %s: %s" % (exc.lineno, exc.msg)}
    findings: List[Finding] = []
    tests = [node for node in ast.walk(tree)
             if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
             and node.name.startswith("test")]
    for test in tests:
        asserts = _assertions(list(ast.walk(test)))
        if not asserts:
            for node in ast.walk(test):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                        and node.func.attr in ("raises", "warns", "fail"):
                    asserts.append(node)  # pytest.raises is an assertion
        if not asserts:
            findings.append(Finding(test.name, test.lineno, "no-assertion",
                                    "test body has no assertion or raises()"))
            continue
        for node in asserts:
            if isinstance(node, ast.Assert) and _is_constant(node.test):
                findings.append(Finding(test.name, node.lineno, "constant-assertion",
                                        "asserts a constant"))
    return {"ok": not findings, "findings": [f.as_dict() for f in findings],
            "tests": len(tests), "parse_error": None}


def validate_files(paths: List[str]) -> Dict[str, Any]:
    rows = []
    for path in paths:
        with open(path, "r", encoding="utf-8") as handle:
            report = inspect_source(handle.read())
        rows.append({"path": path, **report})
    return {"files": rows, "ok": all(row["ok"] for row in rows),
            "findings": sum(len(row["findings"]) for row in rows)}
