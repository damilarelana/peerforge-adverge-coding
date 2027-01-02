"""Expected-value routing, entanglement, probing, and weight tuning."""
from __future__ import annotations

import pytest

from adverge.routing.dynamic_tuner import RoutingTuner, Weight
from adverge.routing.entanglement import correlation, detect
from adverge.routing.jev_router import Route, choose, expected_value
from adverge.routing.offdiag_probes import choose as probe, schedule


def test_expected_value_prefers_gain_over_cost():
    cheap = Route("cheap", 0.9, 0.05)
    pricey = Route("pricey", 0.95, 2.0)
    report = choose([pricey, cheap], task_value=1.0)
    assert report["chosen"] == "cheap"
    assert expected_value(cheap, 1.0) == 0.85
    assert report["skipped"] == ["pricey"]
    assert choose([pricey], task_value=0.1)["chosen"] is None
    with pytest.raises(ValueError):
        Route("x", 1.5, 0.0)


def test_entanglement_needs_aligned_series():
    assert correlation([1, 2, 3], [2, 4, 6]) == 1.0
    report = detect({"a": [1, 2, 3, 4, 5], "b": [2, 4, 6, 8, 10],
                     "c": [5, 1, 4, 2, 3]})
    assert report["entangled"] is True
    assert report["pairs"][0]["correlation"] == 1.0
    short = detect({"a": [1, 2], "b": [2, 4]})
    assert short["unknown"] == [["a", "b"]] and short["entangled"] is False
    with pytest.raises(ValueError):
        detect({}, threshold=0)


def test_offdiagonal_probes_are_seeded():
    options = ["a", "b", "c"]
    first = probe(options, best="a", rate=1.0, seed=7)
    assert first["explored"] is True and first["choice"] in ("b", "c")
    assert probe(options, best="a", rate=0.0)["choice"] == "a"
    plan = schedule(options, best="a", rounds=20, rate=0.5, seed=3)
    assert plan["explored"] > 0 and len(plan["rounds"]) == 20
    assert schedule(options, best="a", rounds=20, rate=0.5, seed=3) == plan


def test_routing_tuner_clamps_and_records():
    tuner = RoutingTuner()
    tuner.add(Weight("p1", 0.5, step=0.3))
    assert tuner.observe("p1", success=True)["after"] == 0.8
    tuner.observe("p1", success=True)
    assert tuner.values()["p1"] == 1.0
    noop = tuner.observe("p1", success=True)
    assert noop["after"] == noop["before"]
    assert len(tuner.history) == 2
    with pytest.raises(KeyError):
        tuner.observe("missing", success=True)
    with pytest.raises(ValueError):
        tuner.add(Weight("p1", 0.5))
