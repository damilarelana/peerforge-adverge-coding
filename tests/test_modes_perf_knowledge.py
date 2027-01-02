"""AC integrity, convergence, exhaustion, performance, and knowledge helpers."""
from __future__ import annotations

import pytest

from adverge.knowledge.eph import Ephemeral
from adverge.knowledge.exploration import allocate
from adverge.knowledge.gated_evolution import evaluate as gated
from adverge.knowledge.hci import confirm
from adverge.knowledge.mda_proposer import propose
from adverge.knowledge.scientific_graph import build as build_graph
from adverge.knowledge.skill_evaluator import evaluate as eval_skill
from adverge.modes.ac_integrity import check as ac_check
from adverge.modes.convergence import decide
from adverge.modes.counterexample_ac import Counterexamples
from adverge.modes.exhaustion_guard import Guard
from adverge.performance.credit_tracker_stub import CreditTracker
from adverge.performance.elastic_memory import ElasticBudget
from adverge.performance.memory import delta, sample
from adverge.performance.mmap_share import SegmentMap
from adverge.performance.orchestrator import choose
from adverge.performance.roofline_profiler import profile
from adverge.performance.state_cache import StageCache


def test_ac_integrity_and_convergence():
    assert ac_check({"drafts": [1], "critics": ["a", "b"], "verification": {"ok": True}})["ok"]
    broken = ac_check({"drafts": []})
    assert broken["problems"] == ["no drafts", "fewer than 2 critics",
                                  "no verification"]
    history = [{"score": 0.8, "objections": []}, {"score": 0.805, "objections": []}]
    assert decide(history, epsilon=0.01)["converged"] is True
    assert decide([{"score": 0.1}])["converged"] is False
    assert decide([{"score": 0.1, "objections": []},
                   {"score": 0.5, "objections": [{"severity": "high"}]}])["converged"] is False


def test_counterexamples_and_exhaustion():
    counterexamples = Counterexamples()
    counterexamples.add("c1")
    assert counterexamples.blocks()["blocks_convergence"] is True
    counterexamples.resolve("c1")
    assert counterexamples.blocks()["blocks_convergence"] is False
    with pytest.raises(KeyError):
        counterexamples.resolve("c1")
    guard = Guard(max_rounds=5, patience=2)
    assert guard.observe(1, 0.5)["stop"] is False
    assert guard.observe(2, 0.5)["stop"] is False
    assert guard.observe(3, 0.5)["stop"] is True
    assert guard.observe(4, 0.5)["reason"] == "no progress"


def test_performance_helpers(tmp_path):
    snap = sample()
    assert "max_rss_kb" in snap
    assert delta({"max_rss_kb": 10}, {"max_rss_kb": 30})["delta_kb"] == 20
    assert delta({"max_rss_kb": None}, snap)["observed"] is False
    budget = ElasticBudget(value=1024, low=256, high=2048, step=128)
    assert budget.adjust(pressure=0.9)["direction"] == 1
    assert budget.adjust(pressure=0.1)["direction"] == -1
    segments = SegmentMap()
    assert segments.add("a", offset=0, size=100)["ok"] is True
    assert segments.add("b", offset=50, size=100)["ok"] is False
    assert segments.as_dict()["a"]["size"] == 100
    chosen = choose([{"id": "fast", "expected_seconds": 2, "cost": 5},
                     {"id": "slow", "expected_seconds": 20, "cost": 1}],
                    deadline_seconds=5)
    assert chosen["chosen"] == "fast"
    assert choose([], deadline_seconds=1)["chosen"] is None
    report = profile(lambda: sum(range(100)), operations=100, bytes_moved=1000)
    assert report["ok"] is True and report["seconds"] >= 0
    failing = profile(lambda: 1 / 0, operations=1, bytes_moved=1)
    assert failing["ok"] is False


def test_state_cache_and_credit_tracker():
    cache = StageCache()
    assert cache.get("generate", {"x": 1}) is None
    cache.put("generate", {"x": 1}, "out")
    assert cache.get("generate", {"x": 1}) == "out"
    assert cache.get("generate", {"x": 2}) is None
    assert cache.stats()["hits"] == 1
    tracker = CreditTracker(cap=1.0)
    assert tracker.charge(0.6)["ok"] is True
    assert tracker.charge(0.6)["ok"] is False
    assert tracker.charge(0.1)["provenance"] == "local-tracker"


def test_knowledge_helpers():
    store = Ephemeral(ttl_seconds=10)
    store.put("k", "v", now=100)
    assert store.get("k", now=105) == "v"
    assert store.get("k", now=111) is None
    allocation = allocate({"a": 3, "b": 1}, budget=10)
    assert allocation["allocation"]["a"] > allocation["allocation"]["b"]
    assert gated(gate={"ok": False, "reason": "red"}, sample=5)["promote"] is False
    assert gated(gate={"ok": True}, sample=3)["promote"] is True
    assert confirm(actor="alice", token="yes", expected="yes")["confirmed"] is True
    assert confirm(actor="", token="yes", expected="yes")["confirmed"] is False
    proposals = propose({"a": {"instability": 0.9}, "b": {"afferent": 6}})
    assert {row["move"] for row in proposals["proposals"]} == {"introduce-facade",
                                                               "stabilize-core"}
    graph = build_graph([{"id": "c1", "supports": ["e1"]}, {"id": "c2"}])
    assert graph["unsupported"] == ["c1", "c2"] and graph["cyclic"] is False
    cyclic = build_graph([{"id": "a", "supports": ["b"]},
                          {"id": "b", "supports": ["a"]}])
    assert cyclic["cyclic"] is True
    assert eval_skill([True] * 4)["state"] == "effective"
    assert eval_skill([True])["state"] == "unproven"
