"""Sentinel, observability, and telemetry contracts (Parts 165, 317, 325)."""
from __future__ import annotations

import json

import pytest

from adverge.observability.config_receipt import (ReceiptError, build, load,
                                                  verify, write)
from adverge.sentinel.base import FunctionDetector, Observation
from adverge.sentinel.intent_drift import DriftDetector, drift_series, overlap, terms
from adverge.sentinel.intervention import LEVELS, escalate, for_score
from adverge.sentinel.kill_switch import KillSwitch
from adverge.sentinel.monitor import FocusMonitor
from adverge.sentinel.registry import DetectorRegistry
from adverge.sentinel.signals import Signal, normalise, severity_for, worst
from adverge.sentinel.trajectory import Trajectory
from adverge.telemetry.sse import encode, encode_batch, heartbeat, parse


def test_signal_bounds_and_severity():
    signal = Signal("drift", 0.8, "off task")
    assert signal.severity == "critical"
    assert severity_for(0.5) == "warning"
    with pytest.raises(ValueError):
        Signal("drift", 1.5)
    assert worst([{"severity": "info"}, {"severity": "warning"}]) == "warning"
    assert normalise([{"kind": "k", "score": 0.9}])[0]["severity"] == "critical"


def test_drift_detector_reacts_to_topic_change():
    detector = DriftDetector(threshold=0.4, alpha=1.0)
    goal_terms = terms("write a python parser with tests")
    assert overlap(goal_terms, goal_terms) == 1.0
    detector.set_goal("write a python parser with tests")
    assert detector.observe(Observation(text="add parser tests for python")) == []
    signals = detector.observe(Observation(text="redecorate the office kitchen"))
    assert signals and signals[0]["kind"] == "intent_drift"
    assert signals[0]["score"] >= 0.4
    series = drift_series(["unrelated chatter", "more unrelated chatter"],
                          "write a python parser")
    assert len(series) == 2


def test_registry_catches_detector_errors():
    def boom(observation):
        raise RuntimeError("detector failed")

    registry = DetectorRegistry([FunctionDetector("boom", boom),
                                 FunctionDetector("quiet", lambda obs: [])])
    result = registry.run(Observation(text="x"))
    assert result["signals"] == []
    assert result["errors"][0]["detector"] == "boom"
    assert registry.names() == ["boom", "quiet"]


def test_monitor_maps_score_to_intervention():
    registry = DetectorRegistry([
        FunctionDetector("drift", lambda obs: [{"kind": "drift", "score": 0.8,
                                                "severity": "critical"}])])
    report = FocusMonitor(registry).observe(Observation(text="x"))
    assert report.kill_switched is False
    assert report.score == 0.8
    assert report.intervention.level == "pause"
    assert report.ok is False
    assert for_score(0.1).level == "none"
    assert for_score(0.95).requires_human is True
    assert escalate(for_score(0.4), for_score(0.9)).level == "stop"
    assert escalate(for_score(0.9), for_score(0.4)).level == "stop"
    assert LEVELS == ("none", "nudge", "redirect", "pause", "stop")


def test_kill_switch_fails_closed(tmp_path):
    switch = KillSwitch(tmp_path / "kill.json")
    assert switch.engaged() is False
    switch.engage("operator stop")
    assert switch.engaged() is True
    switch.release("resume")
    assert switch.engaged() is False
    with pytest.raises(ValueError):
        switch.engage("")
    broken = tmp_path / "broken.json"
    broken.write_text("not json")
    assert KillSwitch(broken).engaged() is True


def test_monitor_honours_kill_switch(tmp_path):
    switch = KillSwitch(tmp_path / "kill.json")
    switch.engage("stop now")
    report = FocusMonitor(DetectorRegistry(), kill_switch=switch).observe(
        Observation(text="x"))
    assert report.kill_switched is True and report.intervention.level == "stop"


def test_trajectory_is_bounded():
    trajectory = Trajectory(maxlen=3)
    for index in range(5):
        trajectory.record("GENERATE" if index % 2 else "VERIFY", note=str(index))
    assert len(trajectory.steps()) == 3
    assert trajectory.last()["note"] == "4"
    assert trajectory.summary()["steps"] == 3


def test_config_receipt_detects_change(tmp_path):
    config = tmp_path / "config.json"
    config.write_text('{"mode": "swarm_convergence"}', encoding="utf-8")
    receipt = build(config, environ={"PATH": "/bin", "SECRET": "x"})
    assert "SECRET" not in receipt["env"]
    assert verify(receipt, config, environ={"PATH": "/bin"})["ok"] is True
    path = write(receipt, tmp_path / "receipt.json")
    assert load(path)["config_sha256"] == receipt["config_sha256"]
    config.write_text('{"mode": "swarm_solo"}', encoding="utf-8")
    result = verify(receipt, config, environ={"PATH": "/bin"})
    assert result["ok"] is False
    assert "hash changed" in result["reasons"][0]
    with pytest.raises(ReceiptError):
        build(tmp_path / "missing.json")


def test_sse_roundtrip_and_heartbeat():
    frame = encode({"type": "graph_transition", "node": "START"}, seq=7)
    assert frame.startswith("id: 7")
    events = parse(frame + heartbeat())
    assert events[0]["node"] == "START" and events[0]["seq"] == 7
    assert events[1]["type"] == "heartbeat"
    batch = encode_batch([{"a": 1}, {"a": 2}], start=10)
    assert [event["seq"] for event in parse(batch)] == [10, 11]