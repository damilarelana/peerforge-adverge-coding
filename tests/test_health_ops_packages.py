"""Blind spots, drift, health circuits, and orchestration helpers."""
from __future__ import annotations

import pytest

from adverge.blind_spots.atlas import Atlas, Gap
from adverge.blind_spots.check import check as gap_check
from adverge.blind_spots.flag import raise_flag, reset
from adverge.blind_spots.gap_logger import GapLogger
from adverge.drift_monitoring.detector import detect
from adverge.drift_monitoring.evaluator import evaluate
from adverge.drift_monitoring.retuner import propose
from adverge.drift_monitoring.sampler import sample
from adverge.health.circuit_registry import CircuitRegistry
from adverge.health.failure_codes import describe
from adverge.health.preflight import run as health_preflight
from adverge.health.route_circuit import check as route_check
from adverge.orchestration.batch import plan as plan_batches
from adverge.orchestration.capacity_scheduler import schedule
from adverge.orchestration.rsi import run as run_rsi
from adverge.orchestration.rsi_regularizer import regularize


def test_atlas_marks_unverified_gaps():
    atlas = Atlas()
    atlas.add(Gap("g1", "spec-gap", "high"))
    atlas.add(Gap("g2", "spec-gap", "low", evidence="line 4"))
    summary = atlas.summary()
    assert summary["gaps"] == 2 and summary["verified"] == 1
    with pytest.raises(ValueError):
        atlas.add(Gap("g1", "spec-gap", "high"))
    with pytest.raises(ValueError):
        Gap("g3", "kind", "catastrophic")


def test_gap_check_and_flags(tmp_path):
    gaps = [{"id": "g1", "kind": "parser", "evidence": "missing lexer"}]
    assert gap_check("lexer is missing", gaps)["touches"] == ["g1"]
    assert gap_check("caching", gaps)["clear"] is True
    assert gap_check("", gaps)["clear"] is False
    reset()
    assert raise_flag("g1")["raised"] is True
    assert raise_flag("g1")["raised"] is False
    logger = GapLogger(tmp_path / "gaps.jsonl")
    logger.log("g1", kind="parser")
    logger.log("g1", kind="parser", evidence="run 2")
    assert logger.counts() == {"g1": 2}


def test_drift_sample_detect_and_policy():
    values = sample(range(10), stride=3)
    assert values["values"] == [0.0, 3.0, 6.0, 9.0]
    report = detect([1.0, 1.0, 1.0], [2.0, 2.0, 2.0])
    assert report["state"] == "drifting"
    assert detect([1.0], [2.0])["state"] == "insufficient"
    assert evaluate(report)["action"] == "retune"
    assert evaluate({"state": "stable"})["action"] == "none"
    step = propose(0.5, direction="up", step=0.9)
    assert step["after"] == 1.0 and step["bounded"] is True
    with pytest.raises(ValueError):
        propose(0.5, direction="sideways")


def test_health_codes_and_circuits():
    assert describe("E_TIMEOUT")["retryable"] is True
    assert describe("E_WHATEVER")["known"] is False
    registry = CircuitRegistry()
    registry.register("api")
    registry.move("api", "open")
    registry.move("api", "half-open")
    assert route_check("r", "api", state="half-open", half_open_probe=True)["allowed"]
    assert route_check("r", "api", state="open")["allowed"] is False
    registry.move("api", "closed")
    with pytest.raises(ValueError):
        registry.move("api", "half-open")
    with pytest.raises(KeyError):
        registry.move("ghost", "open")


def test_health_preflight_blocks_unknowns():
    report = health_preflight({"db": lambda: True})
    assert report["ok"] is True
    mixed = health_preflight({"db": lambda: False, "cache": lambda: 1 / 0})
    assert mixed["ok"] is False and set(mixed["blocked"]) == {"db", "cache"}


def test_batch_and_capacity():
    report = plan_batches(range(7), size=3)
    assert [len(batch) for batch in report["batches"]] == [3, 3, 1]
    assert plan_batches([], size=3)["count"] == 0
    sched = schedule(["a", "b", "c"], capacity=2)
    assert sched["started"] == ["a", "b"] and sched["queued"] == ["c"]
    assert sched["complete"] is False


def test_rsi_loop_and_regularizer():
    scores = iter([0.5, 0.6, 0.55])
    report = run_rsi(3, improve=lambda index: None, measure=lambda: next(scores))
    assert report["best"] == 0.6 and report["accepted"] == 2
    with pytest.raises(ValueError):
        run_rsi(0, improve=lambda index: None, measure=lambda: 1.0)
    assert regularize(0.4)["applied"] == 0.2
    assert regularize(0.4)["clamped"] is False
    assert regularize(1.0)["applied"] == 0.2
