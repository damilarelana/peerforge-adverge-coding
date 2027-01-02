"""Evaluation, membership, skills, and trace packages."""
from __future__ import annotations

import pytest

from adverge.evaluation.calibrate_jev import calibrate as calibrate_jev
from adverge.evaluation.calibrate_trust import calibrate as calibrate_trust
from adverge.evaluation.runner import run as run_eval
from adverge.membership.hook import invoke
from adverge.membership.policy import Policy
from adverge.membership.service import MembershipService
from adverge.skills.create import Skill
from adverge.skills.harness_evolution import evaluate as evolve
from adverge.skills.maintain import Maintainer
from adverge.trace.attribution import attribute
from adverge.trace.data_movement import summarise
from adverge.trace.sequence_state_writer import SequenceWriter


def test_evaluation_runner_and_calibrators():
    report = run_eval([{"id": "a"}, {"id": "b"}], lambda case: case["id"] == "a")
    assert report["verdict"] == "fail" and report["passed"] == 1
    assert run_eval([], lambda case: True)["verdict"] == "no_evidence"
    assert calibrate_jev([{"predicted": 1, "observed": 1}])["state"] == "insufficient"
    calibrated = calibrate_jev([{"predicted": 1, "observed": 1}] * 3)
    assert calibrated["state"] == "calibrated"
    assert calibrate_trust([{"correct": True}] * 5)["level"] == "high"
    assert calibrate_trust([])["level"] == "unproven"


def test_membership_policy_service_and_hook():
    policy = Policy([{"id": "vip", "when": lambda c: c.get("vip"), "admit": True},
                     {"id": "block", "when": lambda c: c.get("banned"),
                      "admit": False}])
    service = MembershipService(policy)
    assert service.apply({"id": "u1", "vip": True})["admitted"] is True
    assert service.apply({"id": "u2", "banned": True})["admitted"] is False
    assert service.admitted() == ["u1"]
    assert Policy().evaluate({})["admitted"] is False
    assert invoke(lambda c: True, {})["admitted"] is True
    assert invoke(lambda c: 1 / 0, {})["admitted"] is False


def test_skill_creation_maintenance_and_evolution():
    with pytest.raises(ValueError):
        Skill("parser")
    skill = Skill("parser", ["code"], "parses valid json")
    assert skill.as_dict()["criterion"] == "parses valid json"
    maintainer = Maintainer(minimum=3)
    assert maintainer.record("s", success=True)["state"] == "unproven"
    maintainer.record("s", success=True)
    assert maintainer.record("s", success=True)["state"] == "active"
    retired = Maintainer(minimum=2, floor=0.8)
    retired.record("s", success=False)
    assert retired.record("s", success=False)["state"] == "retired"
    assert evolve([0.5] * 3, [0.7] * 3)["promote"] is True
    assert evolve([0.5] * 3, [0.4] * 3)["reason"] == "regression"
    assert evolve([0.5], [0.9])["promote"] is False


def test_trace_helpers():
    assert summarise([])["largest"] is None
    report = summarise([{"stage": "io", "bytes": 10}, {"stage": "io", "bytes": 5},
                        {"stage": "cpu", "bytes": 2}])
    assert report["total_bytes"] == 17 and report["largest"] == "io"
    shares = attribute([{"stage": "a", "seconds": 3}, {"stage": "b", "seconds": 1}])
    assert shares["shares"]["a"] == 0.75
    assert attribute([])["stages"] == 0
    writer = SequenceWriter()
    writer.write("start")
    writer.write("end", payload={"ok": True})
    assert writer.replay()["contiguous"] is True
    with pytest.raises(ValueError):
        writer.write("")
