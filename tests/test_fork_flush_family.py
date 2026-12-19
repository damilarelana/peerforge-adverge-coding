"""Fork records, budgets, selection, parking, feedback, running, basins."""
from __future__ import annotations

import pytest

from adverge.fork_and_flush.base import Fork
from adverge.fork_and_flush.budget import ForkBudget
from adverge.fork_and_flush.feedback import Feedback
from adverge.fork_and_flush.park import ParkingLot
from adverge.fork_and_flush.runner import run as run_fork
from adverge.fork_and_flush.selector import select
from adverge.forkflush.basin_detector import detect
from adverge.forkflush.budget import reserve
from adverge.forkflush.fork_runner import run as run_branch
from adverge.forkflush.manager import BranchManager


def test_fork_requires_a_reason():
    with pytest.raises(ValueError):
        Fork("f1", "main", "")
    fork = Fork("f1", "main", "try an alternate parser")
    assert fork.as_dict()["state"] == "open"
    with pytest.raises(ValueError):
        Fork("f2", "main", "reason", budget_usd=0)


def test_fork_budget_stops_at_the_cap():
    budget = ForkBudget(cap_usd=1.0)
    assert budget.charge(0.5)["state"] == "OPEN"
    assert budget.charge(0.5)["state"] == "STOPPED"
    with pytest.raises(ValueError):
        budget.charge(-1)


def test_selection_and_ties_are_deterministic():
    report = select([{"id": "b", "score": 0.8}, {"id": "a", "score": 0.8}])
    assert report["chosen"] == "a"
    assert select([{"id": "x", "score": 0.1}], minimum_score=0.5)["chosen"] is None


def test_parking_refuses_double_park_and_unparks():
    lot = ParkingLot()
    lot.park("f1", reason="low signal")
    assert lot.parked() == ["f1"]
    with pytest.raises(ValueError):
        lot.park("f1", reason="again")
    lot.unpark("f1")
    assert lot.parked() == []
    with pytest.raises(KeyError):
        lot.unpark("missing")


def test_kept_fork_needs_evidence():
    with pytest.raises(ValueError):
        Feedback("f1", kept=True)
    assert Feedback("f1", kept=False).as_dict()["kept"] is False
    assert Feedback("f1", kept=True, evidence="tests passed").as_dict()["kept"] is True


def test_fork_runner_isolates_and_reports_changes(tmp_path):
    source = tmp_path / "src"
    source.mkdir()
    (source / "a.txt").write_text("base")

    def worker(root):
        (root / "a.txt").write_text("changed")
        return "done"

    report = run_fork(worker, source, tmp_path / "work")
    assert report["ok"] is True and report["changed"] is True
    assert report["source_untouched"] is True
    assert (source / "a.txt").read_text() == "base"
    failing = run_fork(lambda root: 1 / 0, source, tmp_path / "work2")
    assert failing["ok"] is False and "ZeroDivision" in failing["error"]


def test_branch_manager_refuses_duplicates():
    manager = BranchManager()
    manager.open("main")
    assert manager.live() == ["main"]
    with pytest.raises(ValueError):
        manager.open("main")
    manager.close("main")
    assert manager.live() == []
    with pytest.raises(KeyError):
        manager.close("ghost")


def test_forkflush_budget_and_runner():
    assert reserve(1.0, 0.5, amount_usd=0.5)["ok"] is True
    refused = reserve(1.0, 0.9, amount_usd=0.2)
    assert refused["ok"] is False and refused["remaining"] == 0.1
    assert run_branch(lambda: 3)["value"] == 3
    assert run_branch(lambda: 1 / 0)["ok"] is False


def test_basin_detection_needs_two_members():
    report = detect({"a": 0.11, "b": 0.12, "c": 0.9}, buckets=5)
    assert report["detected"] is True
    assert report["basins"][0]["members"] == ["a", "b"]
    assert detect({"a": 0.11}, buckets=5)["detected"] is False
