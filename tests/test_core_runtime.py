"""Checkpoints, rollback plans, run state, and stage contracts."""
from __future__ import annotations

import pytest

from adverge.core.checkpoint import Checkpoint, load, save
from adverge.core.contract import Contract, check
from adverge.core.rollback import Step, plan
from adverge.core.state import RunState


def test_checkpoint_round_trip(tmp_path):
    checkpoint = Checkpoint("run-1", 2, 3, {"a": "h1"}, "2026-11-03T00:00:00Z")
    save(tmp_path, checkpoint)
    assert save(tmp_path, Checkpoint("run-1", 2, 4)).is_file()
    loaded = load(tmp_path, "run-1")
    assert loaded.round == 4
    with pytest.raises(FileNotFoundError):
        load(tmp_path, "missing")
    with pytest.raises(ValueError):
        Checkpoint("", 0, 0)


def test_rollback_plan_reverses_order():
    report = plan([Step("a", "undo-a"), Step("b", "undo-b")])
    assert report["rollback_order"] == ["undo-b", "undo-a"]
    assert report["ok"] is True
    assert plan([Step("a", "a")])["ok"] is False
    assert plan([])["ok"] is False


def test_state_machine_rejects_illegal_moves():
    state = RunState()
    state.move("generating")
    state.move("critiquing")
    with pytest.raises(ValueError):
        state.move("done")
    with pytest.raises(ValueError):
        state.move("invented")
    state.move("revising")
    state.move("verifying")
    state.move("promoting")
    state.move("done")
    assert state.terminal() is True
    assert len(state.history) == 6
    with pytest.raises(ValueError):
        state.move("generating")


def test_contract_reports_missing_and_extra():
    contract = Contract("verify", requires={"drafts"}, promises={"report"})
    ok = check(contract, ["report"], available=["drafts"])
    assert ok["ok"] is True
    missing = check(contract, [], available=[])
    assert missing["missing_inputs"] == ["drafts"]
    assert missing["missing_promises"] == ["report"]
    extra = check(contract, ["report", "surprise"], available=["drafts"])
    assert extra["extra"] == ["surprise"]
