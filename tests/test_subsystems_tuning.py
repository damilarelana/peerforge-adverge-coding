"""Memory tiers, modularity, tuning, endurance, rollout, decisions, backoff."""
from __future__ import annotations

import pytest

from adverge.subsystems.conformity_detector import detect as detect_conformity, similarity
from adverge.subsystems.dynamic_tuner import Knob, Tuner
from adverge.subsystems.endurance import Window, report as endurance_report
from adverge.subsystems.explainer import build as build_explanation, render
from adverge.subsystems.local_decision import Rule, decide, decide_or
from adverge.subsystems.memory_manager import MemoryManager
from adverge.subsystems.modularity_checker import build_graph, cycles, report
from adverge.subsystems.peak_hours_robustness import backoff, is_peak, schedule
from adverge.subsystems.profile_deriver import derive
from adverge.subsystems.rollout_roulette import Rollout, choose, replay


def test_memory_promotes_hot_items_before_eviction():
    memory = MemoryManager(working_capacity=2, promote_at=2)
    memory.put("hot", "value")
    assert memory.get("hot") == "value"
    assert memory.get("hot") == "value"
    memory.put("x", 1)
    memory.put("y", 2)  # evicts "hot", which was accessed twice
    assert memory.stats()["promotions"] == 1
    assert memory.get("hot") == "value"
    assert memory.get("missing", "fallback") == "fallback"
    with pytest.raises(ValueError):
        MemoryManager(working_capacity=0)


def test_modularity_reports_cycles_and_coupling():
    sources = {
        "adverge/a.py": "from adverge import b\n",
        "adverge/b.py": "from adverge import a\n",
        "adverge/c.py": "from adverge import a\nimport os\n",
    }
    graph = build_graph(sources)
    assert graph["adverge/a.py"] == ["adverge/b.py"]
    found = cycles(graph)
    assert len(found) == 1
    assert set(found[0]) == {"adverge/a.py", "adverge/b.py"}
    report_ = report(sources)
    assert report_["ok"] is False
    assert report_["coupling"]["adverge/a.py"]["afferent"] == 2
    assert report_["coupling"]["adverge/c.py"]["instability"] == 1.0


def test_tuner_clamps_and_records_reasons():
    tuner = Tuner()
    tuner.add(Knob("concurrency", value=4, low=1, high=8, step=2))
    changed = tuner.apply("concurrency", direction=1, reason="queue is deep")
    assert changed["after"] == 6
    assert tuner.apply("concurrency", direction=0, reason="no signal")["after"] == 6
    for _ in range(5):
        tuner.apply("concurrency", direction=1, reason="more")
    assert tuner.values()["concurrency"] == 8
    assert len(tuner.history) == 2, "a clamped no-op is not recorded"
    with pytest.raises(ValueError):
        tuner.apply("concurrency", direction=1, reason="")
    with pytest.raises(KeyError):
        tuner.apply("missing", direction=1, reason="x")
    with pytest.raises(ValueError):
        Knob("bad", 1, 5, 1)


def test_endurance_flags_a_consistent_decline():
    declining = [Window("w1", 9, 10, 1.0), Window("w2", 7, 10, 1.2),
                 Window("w3", 5, 10, 1.4)]
    report_ = endurance_report(declining)
    assert report_["state"] == "declining"
    assert report_["rate_slope"] < 0
    assert report_["latency_slope"] > 0
    assert report_["overall_rate"] == 0.7
    stable = endurance_report([Window("w1", 8, 10, 1.0)])
    assert stable["state"] == "stable"
    assert endurance_report([])["ok"] is False
    with pytest.raises(ValueError):
        Window("w", 11, 10, 1.0)


def test_rollout_is_seeded_and_skips_disabled():
    rollouts = [Rollout("a", 0.0), Rollout("b", 1.0), Rollout("c", 1.0, enabled=False)]
    first = choose(rollouts, seed=7)
    assert first["selected"] == "b"
    assert first["weights"] == {"b": 1.0}
    assert choose([Rollout("a", 0.0)]) is None
    counts = replay([Rollout("b", 1.0), Rollout("c", 1.0)], seeds=list(range(20)))
    assert set(counts) == {"b", "c"}


def test_local_decision_uses_priority_and_default():
    rules = [
        Rule("low", when=lambda facts: True, then="stop", priority=0),
        Rule("high", when=lambda facts: facts.get("fatal"), then="escalate",
             priority=10),
    ]
    assert decide(rules, {"fatal": True})["rule"] == "high"
    assert decide(rules, {})["outcome"] == "stop"
    assert decide([], {}) is None
    defaulted = decide_or([], {}, default="continue")
    assert defaulted["defaulted"] is True
    with pytest.raises(ValueError):
        decide([Rule("boom", when=lambda facts: 1 / 0, then="x")], {})


def test_backoff_widens_at_peak_and_is_reproducible():
    off = backoff(3, hour=12, seed=1)
    peak = backoff(3, hour=10, seed=1)
    assert peak.peak is True and off.peak is False
    assert peak.seconds > off.seconds
    assert backoff(3, hour=10, seed=1) == peak
    assert is_peak(10) is True and is_peak(3) is False
    assert len(schedule(4)) == 4
    with pytest.raises(ValueError):
        backoff(0)
    with pytest.raises(ValueError):
        is_peak(24)


def test_profile_derivation_marks_provenance_and_clamps():
    derived = derive({})
    assert derived["provenance"]["concurrency"] == "derived"
    assert derived["clamped"] == []
    declared = derive({"concurrency": 99, "timeout_seconds": "45"})
    assert declared["concurrency"] == 16
    assert declared["timeout_seconds"] == 45
    assert declared["provenance"]["concurrency"] == "declared"
    assert declared["clamped"] == ["concurrency"]
    assert derive({"retries": "not-a-number"})["retries"] == 2


def test_conformity_detection_names_the_cluster():
    drafts = {"a": "the parser reads a file and returns tokens",
              "b": "the parser reads a file and returns tokens",
              "c": "a completely different answer about caching"}
    report_ = detect_conformity(drafts, threshold=0.8)
    assert report_["conformity"] is True
    assert report_["clusters"][0]["members"] == ["a", "b"]
    assert similarity("", "x") == 0.0
    assert detect_conformity({"a": "x", "b": "y"}, threshold=0.9)["conformity"] is False
    with pytest.raises(ValueError):
        detect_conformity(drafts, threshold=0)


def test_explanation_requires_findings():
    explanation = build_explanation("run t-1", [
        {"detail": "coverage 0.91", "implication": "one branch untested",
         "action": "add a case"},
    ])
    assert explanation.complete is True
    text = render(explanation)
    assert "## Observed" in text and "add a case" in text
    with pytest.raises(ValueError):
        build_explanation("run t-1", [])
    with pytest.raises(ValueError):
        build_explanation("", [{"detail": "x"}])
