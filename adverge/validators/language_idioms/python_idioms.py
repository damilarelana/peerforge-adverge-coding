"""Python language-idiom validator (Part 112, Part 328).

Deterministic AST rules for the defects that repeat in generated Python:
mutable default arguments, bare excepts, star imports, missing return
annotations, and functions long enough to hide a bug.
"""
from __future__ import annotations

import ast
from pathlib import Path
from typing import List

from adverge.validators.base import Finding, Validator


class PythonIdioms(Validator):
    name = "python_idioms"
    suffixes = (".py",)

    def __init__(self, *, max_function_lines: int = 80):
        self.max_function_lines = max_function_lines

    def check(self, path: Path, text: str) -> List[Finding]:
        try:
            tree = ast.parse(text)
        except SyntaxError as exc:
            return [Finding("py-syntax", "does not parse: %s" % exc.msg,
                            "error", exc.lineno or 0, str(path))]
        findings: List[Finding] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                findings.extend(self._function(node, path))
            elif isinstance(node, ast.ExceptHandler) and node.type is None:
                findings.append(Finding("py-bare-except", "except: catches everything",
                                        "error", node.lineno, str(path)))
            elif isinstance(node, ast.ImportFrom) and any(
                    alias.name == "*" for alias in node.names):
                findings.append(Finding("py-star-import", "star import hides names",
                                        "warning", node.lineno, str(path)))
        return findings

    def _function(self, node: ast.FunctionDef, path: Path) -> List[Finding]:
        findings = []
        defaults = list(node.args.defaults)
        for arg, default in zip(node.args.args[-len(defaults):] if defaults else [],
                                defaults):
            if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                findings.append(Finding(
                    "py-mutable-default",
                    "mutable default for %s is shared between calls" % arg.arg,
                    "error", node.lineno, str(path)))
        if node.returns is None:
            findings.append(Finding(
                "py-untyped-return", "%s has no return annotation" % node.name,
                "warning", node.lineno, str(path)))
        span = (node.end_lineno or node.lineno) - node.lineno
        if span > self.max_function_lines:
            findings.append(Finding(
                "py-long-function",
                "%s is %d lines (limit %d)" % (node.name, span,
                                               self.max_function_lines),
                "warning", node.lineno, str(path)))
        return findings


def check_text(text: str, *, path: Path = Path("<memory>")) -> List[Finding]:
    return PythonIdioms().check(path, text)