"""Artifact manifests, decision records, evaluation, hill-climbing, vendor scan."""
from __future__ import annotations

import hashlib

import pytest

from adverge.integrity.agent_artifacts import build, verify
from adverge.integrity.cdr import Decision, validate
from adverge.integrity.eval_discipline import compare, comparable
from adverge.integrity.hillclimb import HillClimb
from adverge.integrity.lang_abstraction import scan
from adverge.integrity.oracle import Oracle, ask


def test_artifact_manifest_detects_missing_and_changed(tmp_path):
    target = tmp_path / "a.py"
    target.write_text("print(1)\n")
    manifest = build(tmp_path, ["a.py"])
    assert verify(tmp_path, manifest["artifacts"].values())["ok"] is True
    entry = {"path": "a.py", "sha256": "0" * 64, "bytes": 9}
    assert verify(tmp_path, [entry])["failed"][0]["problem"] == "hash mismatch"
    assert verify(tmp_path, [{"path": "ghost.py"}])["failed"][0]["problem"] == "missing"
    with pytest.raises(FileNotFoundError):
        build(tmp_path, ["ghost.py"])


def test_decision_record_requires_evidence_and_falsifier():
    with pytest.raises(ValueError):
        Decision("D1", "change x", "because", [], "falsifier")
    with pytest.raises(ValueError):
        Decision("D1", "change x", "because", ["test"], "")
    record = Decision("D1", "change x", "because", ["pytest: 374 passed"],
                      "fails if the suite regresses")
    assert validate([record])["ok"] is True
    assert validate([record, record])["duplicates"] == ["D1"]


def test_eval_discipline_refuses_cross_protocol_comparison():
    left = {"metric": "accuracy", "n": 100, "seeds": 3, "model": "m1",
            "dataset": "d", "score": 0.8}
    assert compare(left, dict(left, score=0.85))["delta"] == 0.05
    bad = compare(left, dict(left, model="m2"))
    assert bad["valid"] is False
    assert comparable(left, dict(left, n=50))["differences"][0]["field"] == "n"


def test_hillclimb_accepts_only_real_improvements():
    climb = HillClimb(epsilon=0.05)
    assert climb.offer("a", 0.7)["verdict"] == "accepted"
    assert climb.offer("b", 0.72)["verdict"] == "rejected"
    assert climb.offer("c", 0.8)["verdict"] == "accepted"
    assert climb.best == "c" and climb.best_score == 0.8
    assert climb.summary()["rejected"] == 1
    with pytest.raises(ValueError):
        HillClimb(epsilon=-1)


def test_lang_abstraction_finds_vendor_names(tmp_path):
    bad = tmp_path / "engine.py"
    bad.write_text("provider = 'openai'\n")
    report = scan([bad])
    assert report["ok"] is False
    assert report["findings"][0]["vendor"] == "openai"
    ok_file = tmp_path / "harnesses.py"
    ok_file.write_text("provider = 'openai'\n")
    assert scan([ok_file], allow=["harnesses"])["ok"] is True


def test_oracle_error_is_not_agreement():
    passing = Oracle("checksum", lambda value: value == "ok", "fixture")
    assert ask([passing], "ok")["ok"] is True
    failing = Oracle("checksum", lambda value: value == "no", "fixture")
    assert ask([failing], "ok")["failed"][0]["state"] == "fail"
    exploding = Oracle("checksum", lambda value: 1 / 0, "fixture")
    assert ask([exploding], "ok")["failed"][0]["state"] == "error"
    with pytest.raises(ValueError):
        Oracle("", lambda v: True, "x")
