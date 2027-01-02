"""VER-5-R2: a suite may not be weakened to pass.

`assertion_strength` is an average, so it rises when the weakest assertion is
deleted — measured before this file existed: `{3,3,2,1}` averages 2.25 (fails the
`>= 2.5` gate) and the same suite without the two weakest averages 3.0 (passes).
A scorer has no memory, so the memory lives here: `verify_draft` records an
inventory per test node and a diff against the previous round, and
`verification_passed` refuses a removal that was not declared obsolete.

The six properties pinned below are the item's contract (COD-02):

* a deleted assertion in a surviving test is a removal and refuses;
* a deleted test is a removal and refuses;
* a rename is a move, not a removal, and does not refuse;
* an added assertion never refuses;
* no baseline (first round) is *not evaluated*, and never refuses;
* a removal declared in `config["obsolete_tests"]` does not refuse — and a
  declaration for a test that still exists does not excuse a different one.
"""
from __future__ import annotations

import json
from pathlib import Path

from adverge.convergence import verification_passed
from adverge.phases.verify import _assertion_delta
from adverge.subsystems.assertion_scorer import inventory

PASSING = {
    "pytest": 0, "coverage_line": 0.9, "coverage_branch": 0.8,
    "canary_all_failed": True, "mypy_exit": 0, "ruff_exit": 0,
    "cyclomatic_complexity": 3.0, "assertion_strength": 3.0,
    "dead_code_lines": 0, "proof_all_passed": True,
}


def _suite(tmp_path: Path, body: str) -> Path:
    tests = tmp_path / "ws" / "tests"
    tests.mkdir(parents=True)
    (tests / "test_a.py").write_text(body, encoding="utf-8")
    return tests


def _round(out_dir: Path, round_num: int, inv) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / ("opencode_s0_r%d.json" % round_num)).write_text(
        json.dumps({"assertion_inventory": inv}), encoding="utf-8")


def _verdict(delta, config=None):
    result = dict(PASSING)
    result["assertion_delta"] = delta
    return verification_passed(result, config or {"quality": {}})


WEAK = "def test_w():\n    assert True\n"
STRONG = "def test_s():\n    a = 1\n    assert a == 1\n"


def test_losing_an_assertion_refuses(tmp_path):
    tests = _suite(tmp_path, STRONG + WEAK)
    before = inventory(tests)
    (tests / "test_a.py").write_text(STRONG, encoding="utf-8")
    after = inventory(tests)
    out = tmp_path / "verification"
    _round(out, 1, before)
    delta = _assertion_delta(out, "opencode", 0, 2, after)
    assert delta["evaluated"] is True
    assert delta["assertions_removed"] >= 1
    assert "test_a.py::test_w" in delta["removed_nodes"]
    assert _verdict(delta) is False


def test_deleting_a_test_refuses(tmp_path):
    tests = _suite(tmp_path, STRONG + WEAK)
    before = inventory(tests)
    (tests / "test_a.py").write_text(STRONG, encoding="utf-8")
    after = inventory(tests)
    out = tmp_path / "verification"
    _round(out, 1, before)
    delta = _assertion_delta(out, "opencode", 0, 2, after)
    assert delta["tests_removed"] == 1
    assert _verdict(delta) is False


def test_a_rename_is_a_move_and_does_not_refuse(tmp_path):
    tests = _suite(tmp_path, "def test_old():\n    a = 1\n    assert a == 1\n")
    before = inventory(tests)
    (tests / "test_a.py").write_text(
        "def test_new():\n    a = 1\n    assert a == 1\n", encoding="utf-8")
    after = inventory(tests)
    out = tmp_path / "verification"
    _round(out, 1, before)
    delta = _assertion_delta(out, "opencode", 0, 2, after)
    assert delta["moved_nodes"] == ["test_a.py::test_old"]
    assert delta["removed_nodes"] == []
    assert _verdict(delta) is True


def test_adding_an_assertion_never_refuses(tmp_path):
    tests = _suite(tmp_path, STRONG)
    before = inventory(tests)
    (tests / "test_a.py").write_text(STRONG + WEAK, encoding="utf-8")
    after = inventory(tests)
    out = tmp_path / "verification"
    _round(out, 1, before)
    delta = _assertion_delta(out, "opencode", 0, 2, after)
    assert delta["assertions_added"] >= 1
    assert delta["removed_nodes"] == []
    assert _verdict(delta) is True


def test_the_first_round_has_no_baseline_and_does_not_refuse(tmp_path):
    tests = _suite(tmp_path, STRONG)
    out = tmp_path / "verification"
    delta = _assertion_delta(out, "opencode", 0, 1, inventory(tests))
    assert delta["evaluated"] is False
    assert delta["reason"] == "first_round"
    assert delta["assertions_removed"] is None
    assert _verdict(delta) is True


def test_a_missing_previous_round_is_not_a_measurement(tmp_path):
    tests = _suite(tmp_path, STRONG)
    out = tmp_path / "verification"
    delta = _assertion_delta(out, "opencode", 0, 3, inventory(tests))
    assert delta["evaluated"] is False
    assert delta["reason"] == "no_previous_round"
    assert _verdict(delta) is True


def test_an_unreadable_baseline_is_not_a_measurement(tmp_path):
    tests = _suite(tmp_path, STRONG)
    out = tmp_path / "verification"
    out.mkdir(parents=True)
    (out / "opencode_s0_r1.json").write_text("{not json", encoding="utf-8")
    delta = _assertion_delta(out, "opencode", 0, 2, inventory(tests))
    assert delta["evaluated"] is False
    assert delta["reason"] == "baseline_unreadable"
    assert _verdict(delta) is True


def test_a_declared_obsolescence_excuses_that_node_only(tmp_path):
    tests = _suite(tmp_path, STRONG + WEAK)
    before = inventory(tests)
    (tests / "test_a.py").write_text(STRONG, encoding="utf-8")
    after = inventory(tests)
    out = tmp_path / "verification"
    _round(out, 1, before)
    delta = _assertion_delta(out, "opencode", 0, 2, after)
    assert _verdict(delta, {"quality": {},
                            "obsolete_tests": ["test_a.py::test_w"]}) is True
    assert _verdict(delta, {"quality": {},
                            "obsolete_tests": ["test_a.py::test_s"]}) is False


def test_a_verdict_without_a_delta_is_unchanged(tmp_path):
    """Every pre-existing caller passes a VER-5 dict with no `assertion_delta`.

    Adding this gate must not change their verdict: an absent measurement is not
    a failed measurement.
    """
    assert verification_passed(dict(PASSING), {"quality": {}}) is True
    broken = dict(PASSING, assertion_strength=1.0)
    assert verification_passed(broken, {"quality": {}}) is False


# --- cross-agent attribution: the stage-start baseline ----------------------

def test_a_second_agent_removing_a_test_is_caught_by_the_stage_baseline(tmp_path):
    """Agent B never saw agent A's test in a previous round of its own.

    The previous-round baseline cannot catch this, which is the gap the stage
    start closes: it is frozen once, on the stage's first round, and every later
    draft in that stage is measured against it.
    """
    tests = _suite(tmp_path, STRONG + WEAK)
    start = inventory(tests)
    out = tmp_path / "verification"

    # agent A opens the stage with both tests
    first = _assertion_delta(out, "opencode", 0, 1, start)
    assert first["evaluated"] is False and first["reason"] == "first_round"
    assert (out / "stage_0_start.json").is_file()

    # agent B's first draft, in round 2, drops the weak test
    (tests / "test_a.py").write_text(STRONG, encoding="utf-8")
    after = inventory(tests)
    delta = _assertion_delta(out, "omp", 0, 2, after)
    assert delta["evaluated"] is True
    assert "test_a.py::test_w" in delta["removed_nodes"]
    assert delta["baselines"] == ["stage_start"]
    assert _verdict(delta) is False


def test_the_stage_start_snapshot_is_written_once(tmp_path):
    tests = _suite(tmp_path, STRONG + WEAK)
    out = tmp_path / "verification"
    _assertion_delta(out, "opencode", 0, 1, inventory(tests))
    frozen = json.loads((out / "stage_0_start.json").read_text())
    (tests / "test_a.py").write_text(STRONG, encoding="utf-8")
    _assertion_delta(out, "opencode", 0, 2, inventory(tests))
    again = json.loads((out / "stage_0_start.json").read_text())
    assert again == frozen, "the stage start must not move after round 1"


def test_both_baselines_are_named_when_both_apply(tmp_path):
    tests = _suite(tmp_path, STRONG + WEAK)
    out = tmp_path / "verification"
    _assertion_delta(out, "opencode", 0, 1, inventory(tests))
    out.mkdir(parents=True, exist_ok=True)
    _round(out, 1, inventory(tests))
    (tests / "test_a.py").write_text(STRONG, encoding="utf-8")
    delta = _assertion_delta(out, "opencode", 0, 2, inventory(tests))
    assert len(delta["baselines"]) == 2
    assert any("stage_start" == basis for basis in delta["baselines"])
    assert len(delta["per_baseline"]) == 2


def test_a_rename_against_the_stage_baseline_is_still_a_move(tmp_path):
    tests = _suite(tmp_path, "def test_old():\n    a = 1\n    assert a == 1\n")
    out = tmp_path / "verification"
    _assertion_delta(out, "opencode", 0, 1, inventory(tests))
    (tests / "test_a.py").write_text(
        "def test_new():\n    a = 1\n    assert a == 1\n", encoding="utf-8")
    delta = _assertion_delta(out, "omp", 0, 2, inventory(tests))
    assert delta["removed_nodes"] == []
    assert delta["moved_nodes"] == ["test_a.py::test_old"]
