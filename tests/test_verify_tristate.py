"""COD-11: "could not measure" is not "failed", and neither is a verdict.

`verification_passed` is a conjunction of booleans with fail-closed defaults. That
is correct for safety and disastrous for diagnosis: a toolchain that is not
installed reads exactly like a lint failure. The record now carries three states
while the verdict keeps its two.

The invariant that makes this safe is INV-COD-18, and it is pinned twice: the
verdict does not change, and an *unmeasured failing* gate still refuses.
"""
from __future__ import annotations

import json

import pytest

from adverge.convergence import (GATE_STATES, gate_states, gate_verdicts,
                                 pass_rate, unmeasured_checks, verification_passed)
from adverge.phases.verify import _record_gate_states

PASSING = {
    "pytest": 0, "coverage_line": 0.92, "coverage_branch": 0.81,
    "canary_all_failed": True, "property_canary_passed": True,
    "mypy_exit": 0, "ruff_exit": 0, "assertion_strength": 3.0,
    "dead_code_lines": 0, "cyclomatic_complexity": 3.0, "proof_all_passed": True,
}


def test_the_three_states_exist_and_the_verdict_stays_two():
    assert GATE_STATES == ("passed", "failed", "unmeasured")
    states = gate_states(PASSING, {})
    assert set(states.values()) == {"passed"}


def test_a_clean_result_has_no_unmeasured_gate_and_a_full_pass_rate():
    assert unmeasured_checks(PASSING, {}) == []
    assert pass_rate(PASSING, {}) == 1.0


def test_coverage_that_did_not_run_is_unmeasured_not_failed():
    result = dict(PASSING, coverage_available=False)
    states = gate_states(result, {})
    assert states["coverage_line"] == "unmeasured"
    assert states["coverage_branch"] == "unmeasured"
    # the rate is over what was decided: 10 of 12 measured, all passed
    assert pass_rate(result, {}) == 1.0
    assert unmeasured_checks(result, {}) == [
        "coverage_branch:coverage_unavailable",
        "coverage_line:coverage_unavailable"]


def test_a_missing_toolchain_is_unmeasured_while_the_verdict_still_refuses():
    """INV-COD-18: the state changed, the verdict did not."""
    result = dict(PASSING, mypy_available=False, mypy_exit=1)
    assert gate_states(result, {})["mypy_exit"] == "unmeasured"
    assert gate_verdicts(result, {})["mypy_exit"] is False
    assert verification_passed(result, {}) is False
    assert unmeasured_checks(result, {}) == ["mypy_exit:toolchain_missing:mypy"]


def test_an_unmeasured_gate_that_would_have_passed_is_still_not_a_pass():
    """A check that was never evaluated is not a green tick."""
    result = dict(PASSING, canary_applicable=False)
    states = gate_states(result, {})
    assert states["canary_all_failed"] == "unmeasured"
    assert pass_rate(result, {}) == 1.0        # excluded, not counted as a loss
    assert "canary_all_failed:canary_not_applicable" in unmeasured_checks(result, {})


def test_a_timeout_is_unmeasured_and_a_missing_test_directory_is_failed():
    timed_out = dict(PASSING, pytest=1, pytest_timed_out=True)
    assert gate_states(timed_out, {})["pytest"] == "unmeasured"
    # exit 5 means "no tests were collected": that is the draft's failure, not a
    # measurement problem, so it stays `failed`.
    empty = dict(PASSING, pytest=5)
    assert gate_states(empty, {})["pytest"] == "failed"
    assert pass_rate(empty, {}) < 1.0


def test_an_unmeasured_assertion_delta_is_unmeasured_not_a_pass():
    result = dict(PASSING, assertion_delta={"evaluated": False,
                                            "reason": "first_round"})
    assert gate_states(result, {})["assertions_not_removed"] == "unmeasured"
    assert "assertions_not_removed:no_baseline:first_round" in unmeasured_checks(
        result, {})


def test_a_rate_over_no_measurements_is_null_not_zero(monkeypatch):
    """E1: with nothing decided there is nothing to divide by.

    Reaching this through a real result is nearly impossible, which is itself the
    finding: `assertion_strength` is an AST count and has no availability flag, so
    it is always decided. The contract is therefore tested directly, and the next
    test pins the reachable behaviour.
    """
    from adverge import convergence as module
    monkeypatch.setattr(module, "gate_states",
                        lambda result, config: {"pytest": "unmeasured",
                                                "coverage_line": "unmeasured"})
    assert module.pass_rate({}, {}) is None


def test_the_unflagged_gates_are_always_decided():
    """Every availability flag off still leaves the measurable gates decided."""
    result = {"language": "python", "coverage_available": False,
              "complexity_available": False, "canary_applicable": False,
              "dead_code_applicable": False, "mypy_available": False,
              "ruff_available": False, "pytest_timed_out": True}
    states = gate_states(result, {})
    unmeasured = {key for key, state in states.items() if state == "unmeasured"}
    assert "assertion_strength" not in unmeasured      # an AST count, always measured
    # no delta declared means "not declared", which is measured: an absent flag is
    # never read as an absence of measurement.
    assert "assertions_not_removed" not in unmeasured
    assert len(unmeasured) == 8
    # decided: property_canary (passed), assertion_strength (failed), delta (passed)
    assert pass_rate(result, {}) == pytest.approx(2 / 3, abs=1e-4)


def test_the_rate_excludes_unmeasured_checks_rather_than_counting_them():
    result = dict(PASSING, coverage_available=False, ruff_exit=1)
    # 11 python gates: 8 passed, 1 failed, 2 unmeasured -> 8/9, not 8/11
    assert pass_rate(result, {}) == pytest.approx(8 / 9, abs=1e-4)
    assert gate_states(result, {})["ruff_exit"] == "failed"


def test_the_recorder_writes_the_three_fields(tmp_path):
    result = dict(PASSING, coverage_available=False)
    _record_gate_states(result, {})
    assert result["gate_states"]["coverage_line"] == "unmeasured"
    assert result["unmeasured_checks"]
    assert result["pass_rate"] == 1.0
    json.dumps(result)          # the record must stay serialisable


def test_an_absent_flag_means_measured_never_unmeasured():
    """A caller that declares nothing keeps the old behaviour exactly."""
    bare = {"pytest": 0, "coverage_line": 0.9, "coverage_branch": 0.8}
    states = gate_states(bare, {})
    assert "unmeasured" not in states.values()


def test_a_non_python_draft_gets_states_over_its_own_keys():
    result = {"language": "typescript", "verification_passed": True,
              "property_canary_passed": True, "proof_required": False}
    states = gate_states(result, {})
    assert set(states) == {"language_verification", "property_canary_passed"}
    assert set(states.values()) <= {"passed", "failed", "unmeasured"}
