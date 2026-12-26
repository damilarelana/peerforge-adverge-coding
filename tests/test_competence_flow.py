"""Pool guard, cross-task evidence, feedback, GEA fallback, modes, preflight."""
from __future__ import annotations

import pytest

from adverge.competence.agent_pool_guard import PoolGuard
from adverge.competence.cross_task_evidence import for_task
from adverge.competence.feedback_loop import FeedbackLoop
from adverge.competence.gea_fallback import resolve
from adverge.competence.mode_integration import validate as validate_mode
from adverge.competence.multilingual_fallback import resolve as translate
from adverge.competence.preflight import run as preflight
from adverge.competence.stage_aggregator import aggregate


def test_pool_guard_caps_each_role():
    guard = PoolGuard({"critic": 1})
    assert guard.acquire("critic")["ok"] is True
    assert guard.acquire("critic")["ok"] is False
    assert guard.release("critic") is True
    assert guard.release("critic") is False
    assert guard.acquire("ghost")["ok"] is False
    with pytest.raises(ValueError):
        PoolGuard({"critic": 0})


def test_evidence_does_not_cross_tasks():
    rows = [{"task_id": "t1", "id": "e1"}, {"task_id": "t2", "id": "e2"}]
    report = for_task("t1", rows)
    assert [row["id"] for row in report["own"]] == ["e1"]
    assert report["borrowed_count"] == 1
    assert for_task("t3", rows)["supported"] is False


def test_feedback_loop_tracks_open_actions():
    loop = FeedbackLoop()
    loop.record(outcome="tests red", action="fix parse")
    assert loop.summary()["open"] == 1
    loop.applied(1)
    assert loop.summary()["closed"] == 1
    with pytest.raises(KeyError):
        loop.applied(99)


def test_gea_fallback_is_labelled():
    local = [{"id": "l"}]
    group = [{"id": "g"}]
    assert resolve(local=local, group=group)["source"] == "local"
    assert resolve(local=[], group=group)["borrowed"] is True
    assert resolve(local=[], group=[])["source"] == "none"


def test_mode_integration_requires_ac_phases():
    assert validate_mode("swarm_convergence", ["generate", "critique", "revise", "verify"])["ok"]
    missing = validate_mode("swarm_convergence", ["generate"])
    assert missing["missing"] == ["critique", "revise", "verify"]
    assert validate_mode("swarm_solo", ["generate"])["ok"] is True


def test_translation_falls_back_and_says_so():
    assert translate("hello", {"fr": "bonjour"}, language="fr")["fallback"] is False
    fallback = translate("hello", {}, language="fr")
    assert fallback["text"] == "hello" and fallback["fallback"] is True
    with pytest.raises(ValueError):
        translate("", {}, language="fr")


def test_preflight_fails_on_unknown_too():
    report = preflight({"config": lambda: True})
    assert report["ok"] is True
    mixed = preflight({"config": lambda: True, "key": lambda: False,
                       "port": lambda: 1 / 0})
    assert mixed["failed"] == ["key"] and mixed["unknown"] == ["port"]
    assert mixed["ok"] is False
    assert preflight({})["ok"] is False


def test_stage_aggregation_requires_every_stage():
    good = aggregate([{"stages": ["generate", "critique", "revise", "verify"],
                       "verification_ok": True}])
    assert good["ok"] is True
    bad = aggregate([{"stages": ["generate"], "verification_ok": True}])
    assert bad["problems"][0]["missing"] == ["critique", "revise", "verify"]
    assert aggregate([])["ok"] is False
