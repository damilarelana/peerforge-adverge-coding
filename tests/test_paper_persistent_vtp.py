"""Paper grounding, persistent stores, RSI grading, and VTP protocols."""
from __future__ import annotations

import pytest

from adverge.paper._backend import Grounding, MemoryBackend
from adverge.paper.grounding_gate import gate
from adverge.paper.slop_harness import evaluate
from adverge.paper.slop_measures import measure
from adverge.persistent.manager import StoreManager
from adverge.persistent.pattern_thinker import think
from adverge.persistent.thought_stream import ThoughtStream
from adverge.rsi.frontier_proposer import propose
from adverge.rsi.grading import grade
from adverge.rsi.ledger_index import build
from adverge.rsi.regularizers import apply, damp
from adverge.vtp.calibrator import calibrate
from adverge.vtp.generator import generate
from adverge.vtp.promoter import promote
from adverge.vtp.schema import Protocol


def test_grounding_requires_a_locator():
    backend = MemoryBackend()
    backend.put(Grounding("c1", "paper"))
    backend.put(Grounding("c2", "paper", "p.4"))
    assert backend.get("c1").verifiable is False
    report = gate([row for row in backend.all()])
    assert report["ungrounded"] == ["c1"] and report["ok"] is False
    assert gate([{"claim_id": "c2", "locator": "p.4"}])["ok"] is True
    with pytest.raises(ValueError):
        Grounding("", "paper")


def test_slop_measures_and_harness():
    clean = measure("The parser reads tokens.")
    assert clean["clean"] is True
    flagged = measure("This revolutionary tool might be seamless.")
    assert flagged["clean"] is False and flagged["hype"] == 2
    report = evaluate([{"id": "ok", "text": "plain text", "clean": True},
                       {"id": "bad", "text": "might work", "clean": True}])
    assert report["false_negatives"] == ["bad"]


def test_store_manager_containment_and_thought_stream(tmp_path):
    manager = StoreManager(tmp_path)
    manager.write("a.txt", "hello")
    assert manager.read("a.txt") == "hello"
    with pytest.raises(ValueError):
        manager.path_for("../escape")
    with pytest.raises(FileNotFoundError):
        manager.read("missing.txt")
    stream = ThoughtStream()
    stream.append("first")
    assert stream.replay()[0]["index"] == 1
    with pytest.raises(ValueError):
        stream.append("  ")
    report = think(["same", "same", "once"])
    assert report["patterns"] == [{"text": "same", "count": 2}]
    assert report["single"] == ["once"]


def test_rsi_grading_and_frontier():
    assert grade(["a"], {"a": True})["verdict"] == "pass"
    assert grade(["a", "b"], {"a": True})["verdict"] == "unmeasured"
    assert grade(["a"], {"a": False})["verdict"] == "fail"
    chosen = propose([{"id": "g1", "value": 2}, {"id": "g2", "value": 5,
                                                 "blocked": True}])
    assert chosen["chosen"] == "g1"
    assert propose([])["chosen"] is None


def test_rsi_ledger_and_regularizers():
    report = build([{"round": 1, "accepted": True}, {"round": 2, "accepted": False},
                    {"round": 0}])
    assert report["rounds"] == 2 and report["accepted"] == 1
    assert damp(0.4) == 0.2
    with pytest.raises(ValueError):
        damp(0.4, factor=0)
    applied = apply(1.0)
    assert applied["applied"] == 0.2 and applied["clipped"] is True


def test_vtp_protocols_and_promotion():
    with pytest.raises(ValueError):
        Protocol("v1", "scenario")
    generated = generate("cold start", ["starts", "logs"])
    assert generated["count"] == 1
    assert generate("x", [])["count"] == 0
    assert promote({"evidence": []})["promoted"] is False
    assert promote({"evidence": ["run 1"]}, failing=1)["state"] == "provisional"
    assert promote({"evidence": ["run 1"]})["state"] == "permanent"
    report = calibrate([{"expectation": "always", "passed": True}] * 3
                       + [{"expectation": "never", "passed": False}] * 3)
    assert report["weak"] == ["always"] and report["strict"] == ["never"]
    assert report["ok"] is False
