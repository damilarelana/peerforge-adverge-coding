"""Mission, proposal, reroute, strategy, supervisor."""
from __future__ import annotations

import pytest

from adverge.core.mission import Mission
from adverge.core.proposal import Proposal
from adverge.core.reroute_adapter import reroute
from adverge.core.strategy import select
from adverge.core.supervisor import Supervisor


def test_mission_requires_acceptance_and_judges():
    with pytest.raises(ValueError):
        Mission("m1", "goal")
    mission = Mission("m1", "goal", acceptance=["tests pass", "docs updated"])
    assert mission.judge({"tests pass": True})["missing"] == ["docs updated"]
    assert mission.judge({"tests pass": True, "docs updated": True})["complete"]
    assert mission.judge({"tests pass": False, "docs updated": True})["failed"] == ["tests pass"]


def test_high_risk_proposal_needs_an_approver():
    with pytest.raises(ValueError):
        Proposal("p1", "change", evidence=[])
    low = Proposal("p1", "change", evidence=["test"])
    assert low.acceptable()["ok"] is True
    high = Proposal("p2", "change", evidence=["test"], risk="high")
    assert high.acceptable()["ok"] is False
    approved = Proposal("p3", "change", evidence=["test"], risk="high", approver="alice")
    assert approved.acceptable()["ok"] is True
    with pytest.raises(ValueError):
        Proposal("p4", "change", evidence=["x"], risk="vibes")


def test_reroute_never_retries_the_same_route():
    candidates = [{"provider": "a", "cost": 1}, {"provider": "b", "cost": 2},
                  {"provider": "c", "cost": 9}]
    report = reroute("a", candidates, budget=5)
    assert report["chosen"] == "b"
    assert reroute("a", candidates, budget=0.5)["chosen"] is None
    assert reroute("a", [{"provider": "a"}], budget=5)["reason"] == "no eligible alternate"


def test_strategy_selection_reports_fallback():
    table = {"debug": ["bug", "failure"], "bench": ["performance"]}
    chosen = select(["bug"], table)
    assert chosen["chosen"] == "debug" and chosen["fallback"] is False
    none = select(["unrelated"], table)
    assert none["chosen"] == "swarm_convergence" and none["fallback"] is True


def test_supervisor_detects_stuck_and_runaway():
    supervisor = Supervisor(heartbeat_limit=10, output_limit=100)
    assert supervisor.inspect("stage", now=0)["state"] == "unknown"
    supervisor.beat("stage", now=100, output_bytes=50)
    assert supervisor.inspect("stage", now=105)["state"] == "running"
    assert supervisor.inspect("stage", now=120)["state"] == "stuck"
    quick = Supervisor(heartbeat_limit=10, output_limit=10)
    quick.beat("s", now=0, output_bytes=50)
    assert quick.inspect("s", now=1)["state"] == "runaway"
