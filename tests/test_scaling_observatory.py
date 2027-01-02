"""Engines, particle filters, verifier, and observatory helpers."""
from __future__ import annotations

import pytest

from adverge.inference_scaling.explore import choose
from adverge.inference_scaling.gpu_engine import GpuEngine
from adverge.inference_scaling.local_engine import LocalEngine
from adverge.inference_scaling.particle_filter import normalize, resample
from adverge.inference_scaling.probabilistic_verifier import verify
from adverge.inference_scaling.resample import draw
from adverge.pattern_observatory.analyzer import analyse
from adverge.pattern_observatory.collector import Collector
from adverge.pattern_observatory.orchestrator import run as run_stages
from adverge.pattern_observatory.soak_monitor import SoakMonitor
from adverge.pattern_observatory.strategic import view
from adverge.pattern_observatory.templater import render


def test_local_engine_refuses_beyond_limits():
    engine = LocalEngine(context_window=100, max_concurrency=2)
    assert engine.admit(50)["allowed"] is True
    assert engine.admit(101)["reason"] == "context window exceeded"
    assert engine.admit(10, concurrency=3)["reason"] == "concurrency exceeded"
    with pytest.raises(ValueError):
        LocalEngine(context_window=0)


def test_gpu_engine_plans_and_refuses_memory_overrun():
    engine = GpuEngine(memory_mb=100, throughput_items_per_second=10)
    plan = engine.plan(5, item_memory_mb=10)
    assert plan["allowed"] is True and plan["seconds"] == 0.5
    assert engine.plan(20, item_memory_mb=10)["allowed"] is False


def test_particle_filter_and_resampling_are_seeded():
    weights = normalize([1, 3])
    assert weights == [0.25, 0.75]
    with pytest.raises(ValueError):
        normalize([0, 0])
    first = resample([1, 3], seed=7)
    assert first == resample([1, 3], seed=7)
    assert first["weights"] == [0.25, 0.75]
    draw_a = draw([1, 3], count=5, seed=2)
    assert draw_a["picks"] == draw([1, 3], count=5, seed=2)["picks"]
    with pytest.raises(ValueError):
        draw([], count=1)


def test_explore_chooses_cheapest_eligible_engine():
    engines = [{"id": "a", "context_window": 100, "cost": 2.0},
               {"id": "b", "context_window": 100, "cost": 1.0},
               {"id": "c", "context_window": 10, "cost": 0.1}]
    assert choose(engines, context_tokens=50, max_cost=5)["chosen"] == "b"
    assert choose(engines, context_tokens=50, max_cost=0.5)["chosen"] is None


def test_probabilistic_verifier_has_an_inconclusive_band():
    assert verify(0.95)["verdict"] == "accept"
    assert verify(0.05)["verdict"] == "reject"
    assert verify(0.5)["verdict"] == "inconclusive"
    with pytest.raises(ValueError):
        verify(1.5)


def test_collector_and_analysis():
    collector = Collector()
    collector.observe("p1", kind="strategy")
    collector.observe("p1", kind="strategy")
    collector.observe("p2", kind="failure")
    report = analyse(collector.rows())
    assert report["dominant"] == "p1" and report["share"] == 0.6667
    assert analyse([])["observed"] is False
    assert view(collector.rows())["dominant"] == "strategy"


def test_orchestrator_and_templater():
    report = run_stages({"collect": lambda: 1, "analyse": lambda: 2,
                         "report": lambda: 3})
    assert report["ok"] is True
    failed = run_stages({"collect": lambda: 1 / 0})
    assert failed["ok"] is False
    rendered = render({"observed": True, "dominant": "p1", "share": 0.5})
    assert rendered["ok"] is True and "p1" in rendered["text"]
    assert render({"observed": True})["missing"] == ["dominant", "share"]


def test_soak_monitor_needs_samples_and_flags_drift():
    monitor = SoakMonitor(minimum_samples=3)
    assert monitor.report()["state"] == "insufficient"
    for value in (1.0, 1.0, 1.5):
        monitor.observe(value)
    assert monitor.report(tolerance=0.1)["state"] == "drifting"
    steady = SoakMonitor(minimum_samples=2)
    steady.observe(10)
    steady.observe(10)
    assert steady.report()["state"] == "stable"
