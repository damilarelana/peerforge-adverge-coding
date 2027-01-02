"""Contracts, invariants, skeletons, reasoning, horizon, discovery, proof."""
from __future__ import annotations

import pytest

from adverge.subsystems.agent_strategies import Strategy, default_registry, select
from adverge.subsystems.clean_room_verifier import Criterion, Observation, verify
from adverge.subsystems.decision_benchmark import score
from adverge.subsystems.discoverability_validator import Route, validate
from adverge.subsystems.formal_proof import check, load
from adverge.subsystems.invariant_checker import Invariant, check as check_invariants, require
from adverge.subsystems.long_horizon import Horizon
from adverge.subsystems.reasoning_meta_judge import judge, supported_ratio
from adverge.subsystems.test_producer import produce
from adverge.subsystems.workflow_contract import Step, validate as validate_workflow


def test_workflow_contract_orders_and_rejects_bad_plans():
    steps = [Step("second", consumes=["a"], produces=["b"]),
             Step("first", produces=["a"])]
    report = validate_workflow(steps, initial=["seed"])
    assert report["ok"] is True
    assert report["order"] == ["first", "second"]
    missing = validate_workflow([Step("x", consumes=["ghost"])])
    assert missing["ok"] is False
    duplicated = validate_workflow([Step("a", produces=["v"]), Step("b", produces=["v"])])
    assert duplicated["ok"] is False
    cyclic = validate_workflow([Step("a", consumes=["b"], produces=["a"]),
                                Step("b", consumes=["a"], produces=["b"])])
    assert cyclic["cycle"] is True
    duplicate = validate_workflow([Step("a"), Step("a")])
    assert duplicate["ok"] is False


def test_invariant_checker_distinguishes_error_from_fail():
    invariants = [
        Invariant("INV-1", "positive", lambda artifact: artifact > 0),
        Invariant("INV-2", "raises", lambda artifact: 1 / 0),
    ]
    report = check_invariants(invariants, 5)
    assert report["ok"] is False
    states = {row["id"]: row["state"] for row in report["results"]}
    assert states["INV-1"] == "pass"
    assert states["INV-2"] == "error"
    assert report["high_failed"] == ["INV-2"]
    with pytest.raises(ValueError):
        require(invariants, 5)
    assert check_invariants([Invariant("INV-3", "x", lambda a: True)], 1)["ok"] is True


def test_test_producer_marks_the_todo():
    source = ("def parse(text, strict=False):\n    return text\n\n"
              "def _hidden():\n    pass\n")
    report = produce(source, module="mod")
    assert report["ok"] is True and report["count"] == 1
    assert "test_parse_returns" in report["source"]
    assert "TODO" in report["source"]
    assert "mod.parse(text=..., strict=...)" in report["source"]
    broken = produce("def f(:\n")
    assert broken["ok"] is False and "line" in broken["error"]


def test_reasoning_judge_flags_unsupported_causation():
    trace = ("The parser drops the last line because it slices wrong.\n"
             "Therefore the contract is violated.\n")
    report = judge(trace)
    assert report["ok"] is False
    assert report["findings"][0]["kind"] == "unsupported-causal"
    supported = judge("The test failed because line 3 raised ValueError.")
    assert supported["ok"] is True
    assert supported_ratio("measured: 3 failures") == 1.0


def test_long_horizon_checkpoints_and_stops():
    horizon = Horizon(max_steps=4, max_seconds=100)
    assert horizon.tick(10)["checkpoint"] is False
    assert horizon.tick(10)["checkpoint"] is False  # 50% is below the 75% line
    assert horizon.tick(10)["checkpoint"] is True   # 75% steps
    stopped = horizon.tick(10)
    assert stopped["state"] == "STOPPED" and stopped["limit"] == "steps"
    assert horizon.remaining()["steps"] == 0
    time_limited = Horizon(max_steps=100, max_seconds=10)
    time_limited.tick(11)
    assert time_limited.status()["limit"] == "seconds"
    with pytest.raises(ValueError):
        Horizon(max_steps=0)


def test_discoverability_finds_orphans_and_dead_links():
    routes = [Route("overview", ["work", "runs"]), Route("work", ["overview"]),
              Route("runs", ["overview"]), Route("hidden", [])]
    report = validate(routes)
    assert report["ok"] is False
    assert report["orphans"] == ["hidden"]
    dead = validate([Route("overview", ["ghost"])])
    assert "unregistered" in dead["problems"][0]["problem"]
    missing_root = validate([Route("work", [])], root="overview")
    assert missing_root["ok"] is False


def test_agent_strategy_selection_reports_matched_signals():
    rows = select(["bug", "regression"], default_registry())
    assert rows[0]["name"] == "debug-first"
    assert rows[0]["matched"] == ["bug", "regression"]
    assert select(["nothing"], default_registry()) == []
    with pytest.raises(ValueError):
        Strategy("empty", "no signals", [])


def test_clean_room_verifier_marks_unshown():
    criteria = [Criterion("C1", "returns tokens"), Criterion("C2", "handles empty")]
    report = verify(criteria, [Observation("C1", "pass", "pytest: 1 passed")])
    assert report["ok"] is False
    assert report["not_shown"] == ["C2"]
    full = verify(criteria, [Observation("C1", "pass"), Observation("C2", "pass")])
    assert full["ok"] is True
    with pytest.raises(ValueError):
        Observation("C1", "maybe")


def test_decision_benchmark_scores_labelled_cases_only():
    report = score([
        {"id": 1, "expected": "accept", "actual": "accept"},
        {"id": 2, "expected": "reject", "actual": "reject"},
        {"id": 3, "expected": "reject", "actual": "accept"},
        {"id": 4, "actual": "accept"},
    ])
    assert report["labelled"] == 3 and report["correct"] == 2
    assert report["accuracy"] == pytest.approx(0.6667, abs=1e-3)
    assert report["confusion"]["reject"]["accept"] == 1
    assert report["ok"] is False


def test_formal_proof_is_fail_closed(tmp_path):
    assert check(tmp_path / "missing.txt")["verdict"] == "cannot_determine"
    empty = tmp_path / "claim.txt"
    empty.write_text("no obligations here\n")
    assert check(empty)["verdict"] == "cannot_determine"
    proof = tmp_path / "proof.txt"
    proof.write_text("- O1: done\n- O2: open\n")
    report = check(proof)
    assert report["verdict"] == "open" and report["open"] == ["O2"]
    proof.write_text("- O1: done\n- O2: done\n")
    assert check(proof)["verdict"] == "proved"
    assert len(load(proof)) == 2
