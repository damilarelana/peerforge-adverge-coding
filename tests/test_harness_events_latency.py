"""Harness, decision backends, epistemic, events, latency, research, efficiency."""
from __future__ import annotations

import pytest

from adverge.decision.backends.adapter import adapt
from adverge.decision.backends.local_verdict import combine
from adverge.decision.backends.null import NullBackend
from adverge.efficiency.admissibility import admit
from adverge.efficiency.targets import compare
from adverge.epistemic.counterfactual_break import test as break_test
from adverge.epistemic.pathway_registry import Pathway, Registry
from adverge.events.bus import Bus
from adverge.events.unified_bus import UnifiedBus
from adverge.harness.async_ops import run as run_async
from adverge.harness.config_refine import refine
from adverge.harness.session_resume import plan as resume_plan
from adverge.harness.tool_policy import decide
from adverge.latency.measurement import summarise
from adverge.latency.slos import evaluate
from adverge.research.belief import update
from adverge.research.graph import build as build_graph
from adverge.skills.verification.create import VerificationSkill
from adverge.skills.verification.maintain import maintain


def test_tool_policy_defaults_to_deny():
    assert decide("read", allow=["read"])["allowed"] is True
    assert decide("deploy", deny=["deploy"])["reason"] == "explicitly denied"
    assert decide("ghost")["allowed"] is False


def test_config_refine_reports_unknown_keys():
    report = refine({"a": 1}, {"a": 2, "typo": 3})
    assert report["config"]["a"] == 2
    assert report["unknown"] == ["typo"]


def test_async_ops_and_resume():
    async def ok():
        return 1

    async def bad():
        raise ValueError("x")

    report = run_async([ok(), bad()])
    assert report["ok"] is False and report["failed"] == 1
    assert resume_plan({"run_id": "r", "stage": 2})["ok"] is True
    assert resume_plan({"run_id": "r"})["missing"] == ["stage"]


def test_decision_backends():
    assert adapt({"verdict": "ACCEPT", "reason": "ok"})["verdict"] == "accept"
    assert adapt({"verdict": "maybe"})["verdict"] == "defer"
    assert adapt({})["valid"] is False
    assert combine(["accept", "reject"])["verdict"] == "reject"
    assert combine([])["verdict"] == "defer"
    assert NullBackend().decide({})["verdict"] == "defer"


def test_epistemic_helpers():
    registry = Registry()
    registry.add(Pathway("deduce", {"axioms"}))
    report = registry.selectable({"axioms"})
    assert report["ready"] == ["deduce"]
    assert registry.selectable(set())["blocked"] == {"deduce": ["axioms"]}
    loaded = break_test("claim", ["e1"], remove="e1")
    assert loaded["load_bearing"] is True
    redundant = break_test("claim", ["e1", "e2"], remove="e1")
    assert redundant["redundant"] is True


def test_event_buses():
    bus = Bus()
    seen = []
    bus.subscribe(lambda event: seen.append(event["kind"]))
    bus.subscribe(lambda event: 1 / 0)
    report = bus.publish({"kind": "start"})
    assert report["delivered"] == 1 and report["errors"] == 1
    assert bus.replay()[0]["kind"] == "start"
    unified = UnifiedBus()
    unified.on("focus", lambda event: None)
    assert unified.emit({"kind": "focus"})["delivered"] == 1
    assert unified.emit({"kind": "other"})["dropped"] is True
    assert unified.dropped == 1


def test_latency_and_research():
    assert summarise([])["p50"] is None
    stats = summarise([100, 200, 300])
    assert stats["p50"] == 200 and stats["within_slo"] is False
    slo = evaluate(300, target_ms=250, budget_ms=100)
    assert slo["state"] == "burning"
    assert evaluate(200, target_ms=250, budget_ms=100)["met"] is True
    belief = update(0.5, 0.9, 0.1)
    assert belief["posterior"] > 0.5
    with pytest.raises(ValueError):
        update(1.5, 0.5, 0.5)
    graph = build_graph([("a", "b"), ("b", "c")])
    assert graph["roots"] == ["a"] and graph["leaves"] == ["c"]


def test_verification_skills_and_efficiency():
    with pytest.raises(ValueError):
        VerificationSkill("check", "")
    skill = VerificationSkill("check", "pytest tests -q")
    assert skill.as_dict()["command"].startswith("pytest")
    assert maintain([True, True, True])["state"] == "active"
    assert maintain([False, False, False])["state"] == "retire"
    assert maintain([True])["state"] == "unproven"
    assert admit(gain=2, cost=1)["admitted"] is True
    assert admit(gain=None, cost=1)["admitted"] is False
    assert admit(gain=2, cost=1, provenance="derived")["admitted"] is False
    assert compare(5, target=None)["verdict"] == "no_target"
    assert compare(5, target=10)["verdict"] == "missed"
