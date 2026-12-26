"""Failure review, improvement streams, RSI, harness adapters."""
from __future__ import annotations

import pytest

from adverge.harnesses.physics_discovery import probe
from adverge.harnesses.prime_agent_adapter import adapt as prime
from adverge.harnesses.skill_state_harness import SkillState
from adverge.self_improvement.failure_reviewer import Review, summarise
from adverge.self_improvement.fcer import rank
from adverge.self_improvement.pattern_rsi import propose
from adverge.self_improvement.regularized_rsi import evaluate
from adverge.self_improvement.rsi_classifier import classify
from adverge.self_improvement.stream import Stream


def test_failure_review_needs_an_action_to_close():
    review = Review("f1", "timeout")
    assert review.closed is False
    report = summarise([review])
    assert report["unreviewed"] == ["f1"]
    review.action = "raise the timeout"
    assert summarise([review])["closed"] == 1
    with pytest.raises(ValueError):
        Review("", "timeout")


def test_stream_replay_counts_malformed(tmp_path):
    stream = Stream(tmp_path / "s.jsonl")
    stream.append({"kind": "delta", "value": 1})
    with pytest.raises(ValueError):
        stream.append({})
    (tmp_path / "s.jsonl").write_text((tmp_path / "s.jsonl").read_text() + "not json\n")
    replay = stream.replay()
    assert len(replay["events"]) == 1 and replay["malformed"] == 1


def test_rsi_classifier_and_regularization():
    assert classify(0.05)["label"] == "better"
    assert classify(0.001)["label"] == "flat"
    assert evaluate([0.5] * 3, [0.9] * 3)["accept"] is True
    assert evaluate([0.5] * 3, [0.52] * 3)["accept"] is False
    assert evaluate([0.5], [0.9])["reason"] == "sample below minimum"


def test_fcer_ranks_counted_evidence():
    report = rank(["timeout", "timeout", "parse"])
    assert report["top"] == "timeout"
    assert report["causes"][0]["share"] == 0.6667
    assert rank([])["observed"] is False


def test_pattern_rsi_proposes_only_repeats():
    failures = [{"signature": "E1"}, {"signature": "E1"}, {"signature": "E2"}]
    report = propose(failures)
    assert [row["signature"] for row in report["proposals"]] == ["E1"]
    assert report["provisional"] == ["E2"]
    with pytest.raises(ValueError):
        propose(failures, minimum=1)


def test_harness_adapters_refuse_missing_fields():
    assert prime({"id": "1", "action": "read"})["harness"] == "prime-agent"
    with pytest.raises(ValueError):
        prime({"action": "read"})


def test_physics_probe_requires_units():
    report = probe("oscillator", [{"name": "k", "value": 2, "unit": "N/m"}])
    assert report["count"] == 1
    with pytest.raises(ValueError):
        probe("oscillator", [{"name": "k", "value": 2}])


def test_skill_state_transitions():
    skill = SkillState()
    skill.move("loading")
    skill.move("ready")
    skill.move("running")
    skill.move("done")
    assert skill.snapshot()["history"] == ["idle", "loading", "ready", "running", "done"]
    with pytest.raises(ValueError):
        skill.move("running")
