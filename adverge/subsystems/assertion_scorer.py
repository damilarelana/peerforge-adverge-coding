"""Assertion strength scorer (Part 3.7, VER-5).

Weighted average over the test suite:

    3  value equality / pytest.raises / multi-clause boolean
    2  truthiness / membership / comparison
    1  bare ``assert x`` / ``assert True``

The gate requires an average >= 2.5. Files without assertions score 0.0.

Two properties the suite number must have, and used to get wrong:

* the suite average is taken over **every** assertion in the suite, not over a
  per-file sample -- ``score_file`` keeps ``grades[:50]`` only as a readable
  sample, and a suite whose strong assertions came first reported 3.0 for a
  true 2.0, which is a gate false pass (VER-5-R1);
* ``assertions`` is the true count, so a caller can enforce a monotonic floor
  against a baseline (a scorer cannot do that by itself: an average rises when
  the weakest assertion is deleted).
"""
from __future__ import annotations

import ast
import hashlib
from pathlib import Path
from typing import Any, Dict, List


def _weight(node: ast.Assert) -> int:
    test = node.test
    if isinstance(test, ast.Compare):
        if any(isinstance(op, (ast.Eq, ast.NotEq, ast.In, ast.NotIn,
                               ast.Is, ast.IsNot)) for op in test.ops):
            return 3
        return 2
    if isinstance(test, ast.BoolOp):
        return 3
    if isinstance(test, ast.Call):
        name = ""
        func = test.func
        if isinstance(func, ast.Attribute):
            name = func.attr
        elif isinstance(func, ast.Name):
            name = func.id
        if name in ("raises", "approx", "fail"):
            return 3
        return 2
    if isinstance(test, ast.Constant):
        return 1
    if isinstance(test, (ast.Name, ast.Attribute, ast.Subscript)):
        return 2
    if isinstance(test, ast.UnaryOp):
        return 2
    return 2


def score_file(path: Path) -> Dict[str, Any]:
    try:
        tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    except (OSError, SyntaxError) as exc:
        return {"assertions": 0, "average": 0.0, "error": str(exc), "grades": []}
    grades: List[int] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            grades.append(_weight(node))
        elif isinstance(node, ast.withitem):
            # with pytest.raises(...): counts as a strong assertion site
            ctx = node.context_expr
            if isinstance(ctx, ast.Call) and isinstance(ctx.func, ast.Attribute):
                if ctx.func.attr == "raises":
                    grades.append(3)
    average = round(sum(grades) / len(grades), 3) if grades else 0.0
    return {"assertions": len(grades), "average": average,
            "grade_sum": sum(grades),
            "grades": grades[:50], "error": None}


def score_suite(tests_dir: Path) -> Dict[str, Any]:
    tests_dir = Path(tests_dir)
    files = sorted(tests_dir.rglob("test_*.py")) if tests_dir.exists() else []
    results = {str(path.relative_to(tests_dir)): score_file(path) for path in files}
    # Weighted by each file's own assertion count and taken from its exact grade
    # sum. `grades` is a 50-item sample for a reader; averaging over it dropped
    # every assertion after the fiftieth of a file and could turn a true 2.0 into
    # a reported 3.0, which passes the >= 2.5 gate (VER-5-R1).
    total = sum(int(result["assertions"]) for result in results.values())
    weighted = sum(int(result.get("grade_sum", 0)) for result in results.values())
    average = round(weighted / total, 3) if total else 0.0
    return {"assertion_strength": average, "assertions": total,
            "files": results}

# --- VER-5-R2: the inventory, so a removal can be refused -------------------
#
# The average above is honest, and it is still raised by *deleting* the weakest
# assertion: {3,3,2,1} averages 2.25, and the same suite without the two weakest
# averages 3.0. A scorer cannot forbid that on its own — it has no memory. The
# inventory gives the verify phase a per-test record to compare against the
# previous round, which is what makes a removal detectable rather than invisible.

def _source_sha(node: ast.AST, source: str) -> str:
    """A stable identity for one test *body*, deliberately blind to its name.

    Hashing the source segment would include ``def test_old():``, so a rename
    would hash differently and be reported as a deleted test plus an added one.
    A rename is a move (INV-COD-05), so the identity is the signature plus the
    decorated statement list, and the function's own name is excluded.
    """
    function = node
    parts = [
        ast.dump(getattr(function, "args", ast.arguments(
            posonlyargs=[], args=[], vararg=None, kwonlyargs=[],
            kw_defaults=[], kwarg=None, defaults=[]))),
        "\n".join(ast.dump(statement) for statement in getattr(function, "body", [])),
        "\n".join(ast.dump(decorator) for decorator in
                 getattr(function, "decorator_list", [])),
    ]
    return hashlib.sha256("\x00".join(parts).encode("utf-8")).hexdigest()


def _test_nodes(tree: ast.AST) -> List[Any]:
    """Module-level `test_*` functions and `Test*` class methods, in order."""
    found: List[Any] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test_"):
                found.append((node.name, node))
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for child in node.body:
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    if child.name.startswith("test_"):
                        found.append(("%s::%s" % (node.name, child.name), child))
    return found


def _param_count(node: Any) -> int:
    args = list(getattr(node.args, "posonlyargs", [])) + list(node.args.args)
    names = [arg.arg for arg in args]
    return len([name for name in names if name not in ("self", "cls")])


def _assertions_in(node: Any) -> List[int]:
    """Every assertion grade inside one test, including `pytest.raises` blocks."""
    grades: List[int] = []
    for child in ast.walk(node):
        if isinstance(child, ast.Assert):
            grades.append(_weight(child))
        elif isinstance(child, ast.withitem):
            context = child.context_expr
            if isinstance(context, ast.Call) and isinstance(context.func, ast.Attribute):
                if context.func.attr in ("raises", "approx"):
                    grades.append(3)
    return grades


def inventory(tests_dir: Path) -> Dict[str, Dict[str, Any]]:
    """One row per pytest node id, keyed `<relative path>::<node>`.

    Each row is `{count, strength_sum, params, body_sha}`. A file that cannot be
    parsed is skipped and its name is reported under `unparseable` by the caller
    comparing the two inventories — it is never silently treated as empty.
    """
    tests_dir = Path(tests_dir)
    rows: Dict[str, Dict[str, Any]] = {}
    files = sorted(tests_dir.rglob("test_*.py")) if tests_dir.exists() else []
    for path in files:
        try:
            source = path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source)
        except (OSError, SyntaxError):
            continue
        relative = path.relative_to(tests_dir).as_posix()
        for name, node in _test_nodes(tree):
            grades = _assertions_in(node)
            rows["%s::%s" % (relative, name)] = {
                "count": len(grades),
                "strength_sum": sum(grades),
                "params": _param_count(node),
                "body_sha": _source_sha(node, source),
            }
    return rows
