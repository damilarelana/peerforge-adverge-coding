"""Any-type detector tests (Part 251)."""
from __future__ import annotations

from adverge.competence.any_type_detector import Finding, typed_ratio, walk_annotations

CLEAN = "def typed(a: int) -> int:\n    return a\n"


def test_clean_module_has_no_findings():
    assert walk_annotations(CLEAN) == []
    assert typed_ratio(CLEAN) == 1.0


def test_unannotated_param_and_return_reported():
    src = "def untyped(a):\n    return a\n"
    findings = walk_annotations(src)
    problems = sorted(f.problem for f in findings)
    assert problems == ["parameter a is unannotated", "return is unannotated"]
    assert all(f.line == 1 for f in findings)
    assert findings[0].as_dict().keys() == {"line", "symbol", "problem", "suggestion"}


def test_any_annotations_reported():
    src = "from typing import Any\n\ndef anyish(x: Any) -> Any:\n    return x\n"
    findings = walk_annotations(src)
    assert len(findings) == 2
    assert all(f.problem.endswith("typed Any") for f in findings)


def test_self_and_cls_exempt():
    src = (
        "class C:\n"
        "    def m(self, x: int) -> None:\n"
        "        return None\n"
    )
    findings = walk_annotations(src)
    assert [f for f in findings if "self" in f.symbol] == []


def test_typed_ratio_between_zero_and_one():
    src = CLEAN + "\ndef bad(a):\n    return a\n"
    ratio = typed_ratio(src)
    assert 0.0 < ratio <= 1.0


def test_findings_are_sorted():
    src = (
        "def b(a):\n"
        "    return a\n"
        "\n"
        "def a(x):\n"
        "    return x\n"
    )
    findings = walk_annotations(src)
    lines = [(f.line, f.symbol) for f in findings]
    assert lines == sorted(lines)


def test_no_functions_returns_zero_ratio():
    assert typed_ratio("x = 1\n") == 0.0
    assert isinstance(Finding(1, "f", "p", "s"), Finding)
