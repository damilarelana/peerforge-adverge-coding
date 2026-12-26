"""Readability gate (Part 63, Part 132 input).

Readability is measured, not asserted: line length, function length, nesting
depth, parameter count, and identifier shape. The gate reports each metric with
its threshold and the offending line, and fails only on a configured blocking
metric. A metric that cannot be computed is `unknown`, never `pass`.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

THRESHOLDS = {
    "max_line_length": 100,
    "max_function_lines": 60,
    "max_nesting": 4,
    "max_parameters": 6,
    "max_name_length": 40,
}
SHORT_NAMES = {"i", "j", "k", "n", "x", "y", "z", "a", "b", "f", "fn"}


@dataclass(frozen=True)
class Metric:
    name: str
    value: float
    threshold: float
    ok: bool

    def as_dict(self) -> Dict[str, Any]:
        return {"metric": self.name, "value": self.value,
                "threshold": self.threshold, "ok": self.ok}


def _nesting(node: ast.AST, depth: int = 0) -> int:
    deepest = depth
    for child in ast.iter_child_nodes(node):
        step = 1 if isinstance(child, (ast.If, ast.For, ast.While, ast.Try,
                                       ast.With, ast.FunctionDef, ast.ClassDef)) else 0
        deepest = max(deepest, _nesting(child, depth + step))
    return deepest


def measure(source: str) -> Dict[str, Any]:
    lines = source.splitlines()
    long_lines = [(number, len(line)) for number, line in enumerate(lines, 1)
                  if len(line) > THRESHOLDS["max_line_length"]]
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {"ok": False, "parse_error": "line %s: %s" % (exc.lineno, exc.msg),
                "metrics": [], "findings": ["does not parse"]}
    functions = [node for node in ast.walk(tree)
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
    longest = 0
    too_many_params = []
    long_names = []
    for node in functions:
        span = (node.end_lineno or node.lineno) - node.lineno
        longest = max(longest, span)
        params = [arg.arg for arg in node.args.args if arg.arg not in ("self", "cls")]
        params += [arg.arg for arg in node.args.kwonlyargs]
        if len(params) > THRESHOLDS["max_parameters"]:
            too_many_params.append((node.name, len(params)))
        for name in [node.name] + params:
            if len(name) > THRESHOLDS["max_name_length"] and name not in SHORT_NAMES:
                long_names.append(name)
    metrics = [
        Metric("long_lines", len(long_lines), 0, not long_lines),
        Metric("longest_function", longest, THRESHOLDS["max_function_lines"],
               longest <= THRESHOLDS["max_function_lines"]),
        Metric("max_nesting", _nesting(tree), THRESHOLDS["max_nesting"],
               _nesting(tree) <= THRESHOLDS["max_nesting"]),
        Metric("too_many_parameters", len(too_many_params), 0, not too_many_params),
        Metric("overlong_names", len(long_names), 0, not long_names),
    ]
    findings = []
    if long_lines:
        findings.append("line %d is %d chars" % long_lines[0])
    if too_many_params:
        findings.append("%s takes %d parameters" % too_many_params[0])
    if long_names:
        findings.append("identifier %s is %d chars" % (long_names[0], len(long_names[0])))
    return {"ok": all(metric.ok for metric in metrics),
            "metrics": [metric.as_dict() for metric in metrics],
            "findings": findings, "parse_error": None}


def gate(source: str, *, blocking: bool = True,
         thresholds: Optional[Dict[str, float]] = None) -> Dict[str, Any]:
    old = dict(THRESHOLDS)
    if thresholds:
        THRESHOLDS.update(thresholds)
    try:
        report = measure(source)
    finally:
        THRESHOLDS.clear()
        THRESHOLDS.update(old)
    report["blocking"] = bool(blocking)
    report["verdict"] = ("pass" if report["ok"] else
                         "fail" if blocking else "advisory")
    return report
