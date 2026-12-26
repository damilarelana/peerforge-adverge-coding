"""Quality and policy contracts (Parts 130, 232, 311, 314, 333, 345)."""
from __future__ import annotations

import pytest

from adverge.policy.escalation import Ladder, classify_failure
from adverge.policy.rsi_guard import assert_safe, validate
from adverge.quality.attribution_decomposition import (WeightError, compare,
                                                       decompose, ranked)
from adverge.quality.critique_diversity_meter import (flag_low_diversity,
                                                      measure)
from adverge.quality.critique_severity_calibrator import calibrate, severity_for
from adverge.quality.lens_assigner import (LENSES, assign, coverage,
                                           is_balanced)
from adverge.quality.progressive_filter import (ProgressiveFilter, Stage,
                                                default_stages)
from adverge.quality.ste_compliance import check as ste_check, simplify


def test_lens_assignment_is_balanced_and_rotates():
    agents = ["a", "b", "c", "d", "e"]
    first = assign(agents)
    assert set(first.values()) == set(LENSES)
    assert is_balanced(first)
    second = assign(agents, offset=1)
    assert first != second
    assert coverage(second) == {lens: 1 for lens in LENSES}
    assert assign([]) == {}


def test_diversity_meter_flags_repetition():
    same = [{"lens": "correctness", "severity": "high",
             "evidence": "same evidence here"} for _ in range(3)]
    report = measure(same)
    assert report["duplicates"] == 2
    assert report["lens_entropy"] == 0.0
    assert flag_low_diversity(report)
    varied = [
        {"lens": "correctness", "severity": "high", "evidence": "no tests at all"},
        {"lens": "security", "severity": "medium", "evidence": "bare except clause"},
        {"lens": "readability", "severity": "low", "evidence": "function has no docstring"},
    ]
    diverse = measure(varied)
    assert diverse["diversity"] > report["diversity"]
    assert diverse["ok"] is True
    assert measure([])["ok"] is False


def test_severity_calibration_moves_one_step():
    high_claim = {"severity": "low", "evidence": "draft does not parse: syntax error"}
    low_claim = {"severity": "high", "evidence": "function has no docstring"}
    report = calibrate([high_claim, low_claim])
    rows = report["objections"]
    assert rows[0]["calibrated_severity"] == "medium"  # low -> medium, not high
    assert rows[1]["calibrated_severity"] == "medium"  # high -> medium
    assert report["changed"] == 2
    assert severity_for(0.9) == "high"


def test_progressive_filter_stops_at_first_failure():
    stages = default_stages()
    assert ProgressiveFilter(stages).run("def f() -> int:\n    return 1\n").passed
    empty = ProgressiveFilter(stages).run("   ")
    assert empty.passed is False and empty.stage == "L1"
    syntax = ProgressiveFilter(stages).run("def f(")
    assert syntax.passed is False and syntax.stage == "L2"
    broken = ProgressiveFilter([Stage("L1", "boom",
                                      lambda payload: (_ for _ in ()).throw(RuntimeError("x")), 1)])
    result = broken.run("anything")
    assert result.passed is False and "checker error" in result.reason


def test_ste_check_reports_and_simplifies():
    report = ste_check("In order to utilize this, we must leverage it. "
                       "This sentence was created by a tool that is very long "
                       "and keeps going and going and going and going and going "
                       "and going and going and going.")
    kinds = {row["kind"] for row in report["violations"]}
    assert "banned-phrase" in kinds
    assert "long-sentence" in kinds
    assert report["blocking"] is False
    assert "In order to" not in simplify("In order to utilize this")
    assert ste_check("Use the tool. Run the test.")["ok"] is True


def test_attribution_splits_exactly():
    report = decompose(0.5, {"tests": 0.5, "coverage": 0.3, "cost": 0.2})
    assert report["attributed"] == 0.5
    assert report["residual"] == 0.0
    assert ranked(report)[0]["factor"] == "tests"
    with pytest.raises(WeightError):
        decompose(1.0, {"a": 0.4, "b": 0.4})
    with pytest.raises(WeightError):
        decompose(1.0, {})
    deltas = compare({"a": 1}, {"a": 3, "b": 2})
    assert deltas["deltas"]["a"] == 2
    assert deltas["deltas"]["b"] is None


def test_escalation_ladder_is_terminal():
    ladder = Ladder(max_attempts=1)
    assert ladder.next("temporary timeout")["rung"] == "retry"
    assert ladder.next("timeout")["rung"] == "reroute"
    assert ladder.next("provider failed")["rung"] == "human"
    final = ladder.next("human declined")
    assert final["terminal"] is True and final["rung"] == "abort"
    assert classify_failure("rate limited") == "retry"
    assert classify_failure("route missing") == "reroute"
    assert classify_failure("logic error") == "human"


def test_rsi_guard_blocks_frozen_surfaces():
    report = validate({"convergence_max_rounds": 5,
                       "tiebreaker_weight": 0.5,
                       "cache_max_entries": 99999,
                       "unknown_knob": 1})
    assert report["allowed"] is False
    reasons = {row["key"]: row["reason"] for row in report["violations"]}
    assert "frozen" in reasons["convergence_max_rounds"]
    assert "frozen" in reasons["tiebreaker_weight"]
    assert "allowlist" in reasons["unknown_knob"]
    assert report["accepted"]["cache_max_entries"] == 4096
    with pytest.raises(PermissionError):
        assert_safe({"mode": "ten_ac"})
    ok = assert_safe({"pool_size": 8, "timeout_s": 30})
    assert ok["accepted"] == {"pool_size": 8, "timeout_s": 30}