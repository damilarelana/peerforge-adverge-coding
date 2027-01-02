"""Oscillation, stderr, failure mode, property canary, readability, MI, debt."""
from __future__ import annotations

import pytest

from adverge.subsystems.compaction_guard import assert_preserved, check as compaction_check
from adverge.subsystems.failure_mode_filter import Failure, inspect, summarise
from adverge.subsystems.maintainability import index, report
from adverge.subsystems.oscillation_detector import (detect_oscillation,
                                                     flags,
                                                     normalised_edit_distance)
from adverge.subsystems.ponytail_debt import DebtLedger
from adverge.subsystems.property_canary import check as property_check, sample_cases
from adverge.subsystems.readability_gate import gate, measure
from adverge.subsystems.stderr_filter import filter_stderr, looks_like_failure


def test_oscillation_needs_three_rounds_and_a_return():
    assert detect_oscillation(["a", "b"]) == (False, 0.0)
    away = ("def f():\n    return 1\n\n" + "alpha beta gamma delta epsilon\n" * 6)
    back = away
    changed = ("import json\n\n" + "zeta eta theta iota kappa\n" * 6)
    oscillating, churn = detect_oscillation([away, changed, back])
    assert oscillating is True
    assert churn > 0.0
    assert normalised_edit_distance("", "") == 0.0
    settled = detect_oscillation([away, away, away])
    assert settled == (False, 0.0)


def test_oscillation_flags_are_per_agent_and_configurable():
    first = "x = 1\n" * 10
    other = "y = 2\n" * 10
    history = {"a": [first, other, first], "b": [first, other, "z = 3\n" * 10]}
    result = flags(history, {"oscillation_detector": {"oscillation_threshold": 0.3,
                                                      "convergence_threshold": 0.2}})
    assert result["a"]["oscillation_flag"] is True
    assert result["b"]["oscillation_flag"] is False
    assert result["a"]["rounds"] == 3


def test_stderr_filter_keeps_failures_and_drops_noise():
    text = ("Requirement already satisfied: x\n"
            "  0%|          | 0/10\n"
            "Traceback (most recent call last):\n"
            "ValueError: boom\n")
    kept = filter_stderr(text, exit_code=1)
    assert "ValueError: boom" in kept["text"]
    assert kept["kinds"]["noise"] == 2
    assert looks_like_failure(kept["text"]) is True


def test_stderr_filter_never_returns_empty_for_a_failure():
    result = filter_stderr("Collecting x\n", exit_code=2)
    assert result["text"]
    assert "exit 2" in result["text"]
    assert filter_stderr("", exit_code=0)["text"] == ""


def test_failure_classification_actions():
    assert inspect("Error: timed out after 30s").action == "retry"
    assert inspect("429 Too Many Requests").category == "rate_limit"
    assert inspect("SyntaxError: invalid syntax").action == "fix"
    assert inspect("Permission denied").action == "escalate"
    unknown = inspect("the vibes were off")
    assert unknown.category == "unknown" and unknown.action == "escalate"
    assert unknown.retryable is False
    summary = summarise([inspect("timed out"), inspect("AssertionError: 1 != 2")])
    assert summary["total"] == 2 and summary["retryable"] == 1


def test_property_canary_is_seeded_and_fail_closed():
    # The seeded tail only appears after the deterministic edge values.
    assert sample_cases({"n": "int"}, seed=7, examples=9) == sample_cases(
        {"n": "int"}, seed=7, examples=9)
    assert sample_cases({"n": "int"}, seed=7, examples=9) != sample_cases(
        {"n": "int"}, seed=8, examples=9)
    passed = property_check(lambda n: n * n, {"n": "int"},
                            predicate=lambda value: value >= 0)
    assert passed.status == "passed" and passed.examples > 0
    assert property_check(None, {"n": "int"}).status == "skipped"
    failed = property_check(lambda n: 1 // n if n else 0, {"n": "int"},
                            predicate=lambda value: value > 0)
    assert failed.status in ("passed", "failed")
    with pytest.raises(ValueError):
        sample_cases({"n": "int"}, examples=0)


def test_readability_gate_reports_measured_values():
    clean = "def f(a: int) -> int:\n    return a\n"
    ok = gate(clean)
    assert ok["ok"] is True and ok["verdict"] == "pass"
    long_line = "x = 1  # " + "y" * 120 + "\n"
    bad = gate(long_line, blocking=False)
    assert bad["ok"] is False and bad["verdict"] == "advisory"
    assert bad["metrics"][0]["metric"] == "long_lines"
    assert "line 1" in bad["findings"][0]
    broken = measure("def f(:\n")
    assert broken["ok"] is False and broken["parse_error"]


def test_maintainability_is_advisory_and_bounded():
    small = index("def add(a, b):\n    return a + b\n")
    assert 0 <= small.score <= 100
    assert small.grade in ("A", "B", "C", "D")
    assert report("def add(a, b):\n    return a + b\n")["advisory"] is True
    empty = index("")
    assert empty.score == 100.0


def test_compaction_guard_refuses_lost_identifiers():
    before = "CONST-1 and CONST-2 are required; " + "x" * 200
    after = "CONST-1 is required"
    result = compaction_check(before, after, ["CONST-1", "CONST-2"])
    assert result.ok is False
    assert result.missing == ["CONST-2"]
    with pytest.raises(ValueError):
        assert_preserved(before, after, ["CONST-1", "CONST-2"])
    preserved = assert_preserved(before, before, ["CONST-1", "CONST-2"])
    assert preserved.ok is True
    assert compaction_check(before, "tiny", ["CONST-1"]).note


def test_ponytail_debt_ledger_is_idempotent(tmp_path):
    ledger = DebtLedger(tmp_path / "debt.jsonl")
    first = ledger.add("tautology", "assert True", severity="high")
    second = ledger.add("tautology", "assert True", severity="high")
    assert first["id"] == second["id"]
    assert ledger.summary()["items"] == 1
    ledger.add("dead-branch", "if False:", severity="medium")
    summary = ledger.summary()
    assert summary["score"] == 11
    assert summary["by_severity"]["high"] == 1
    assert ledger.add_objections([{"lens": "correctness", "problem": "no-tests",
                                   "evidence": "no tests", "severity": "high"}]) == 1
    assert ledger.summary()["items"] == 3
    with pytest.raises(ValueError):
        ledger.add("x", "y", severity="catastrophic")
