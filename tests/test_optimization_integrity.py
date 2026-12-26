"""Memory budgets, prefetch, roofline, and integrity checks."""
from __future__ import annotations

import hashlib

import pytest

from adverge.integrity.fork_and_flush import flush as integrity_flush
from adverge.integrity.goal_alignment import check as alignment
from adverge.integrity.hygiene import scan as hygiene_scan
from adverge.integrity.protocol import require as require_message, validate
from adverge.optimization.memory_manager import allocate
from adverge.optimization.prefetch import plan as plan_prefetch
from adverge.optimization.roofline_observatory import Point, roofline
from adverge.optimization.roofline_observer import Observer


def test_memory_budget_splits_with_a_reserve():
    report = allocate(1000, {"a": 1, "b": 1})
    assert report["reserve"] == 100
    assert report["usable"] == 900
    assert report["allocations"] == {"a": 450, "b": 450}
    assert report["unassigned"] == 0
    with pytest.raises(ValueError):
        allocate(0, {"a": 1})
    with pytest.raises(ValueError):
        allocate(100, {"a": -1})


def test_prefetch_prefers_transitions_then_frequency():
    report = plan_prefetch(["a", "b", "a", "b", "c"])
    assert report["last"] == "c"
    assert report["prefetch"][0] in ("a", "b")
    assert plan_prefetch([])["observed"] is False
    with pytest.raises(ValueError):
        plan_prefetch(["a"], ahead=0)


def test_roofline_classifies_bound():
    memory = roofline(Point(operations=1e9, bytes_moved=1e9, seconds=1.0))
    assert memory["bound"] == "memory"
    compute = roofline(Point(operations=1e13, bytes_moved=1e8, seconds=10.0))
    assert compute["bound"] == "compute"
    zero_bytes = roofline(Point(operations=100, bytes_moved=0, seconds=1.0))
    assert zero_bytes["unclassifiable"] is True
    with pytest.raises(ValueError):
        Point(1, 1, 0)


def test_observer_reports_unknown_before_any_sample():
    observer = Observer()
    assert observer.summary()["bound"] == "unknown"
    observer.observe({"bound": "memory", "efficiency": 0.5})
    observer.observe({"bound": "memory", "efficiency": 0.3})
    summary = observer.summary()
    assert summary["bound"] == "memory"
    assert summary["efficiency"] == 0.4
    with pytest.raises(ValueError):
        observer.observe({"bound": "vibes"})


def test_protocol_validates_envelopes():
    good = {"kind": "request", "from": "a", "to": "b", "id": "m1", "payload": {}}
    assert validate(good)["ok"] is True
    assert require_message(good)["id"] == "m1"
    missing = validate({"kind": "event"})
    assert {row["field"] for row in missing["problems"]} >= {"from", "to", "id"}
    assert validate({"kind": "nope", "from": "a", "to": "b", "id": "1"})["ok"] is False
    with pytest.raises(ValueError):
        require_message({"kind": "request", "from": "a", "to": "b", "id": "1"})


def test_goal_alignment_reports_unsupported_clauses():
    report = alignment(["tests pass", "docs updated"],
                        [{"id": "e1", "clause": "tests pass"}])
    assert report["unsupported"] == ["docs updated"]
    assert report["ok"] is False
    clean = alignment(["tests pass"], [{"id": "e1", "clause": "tests pass"}])
    assert clean["ok"] is True
    orphan = alignment(["tests pass"], [{"id": "e9", "clause": "unrelated"}])
    assert orphan["orphans"] == ["e9"]


def test_hygiene_finds_residue(tmp_path):
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "note.tmp").write_text("x")
    (tmp_path / "empty.txt").write_text("")
    (tmp_path / "ok.txt").write_text("fine")
    report = hygiene_scan(tmp_path)
    problems = {row["path"]: row["problem"] for row in report["findings"]}
    assert problems["__pycache__"] == "cache directory"
    assert problems["note.tmp"] == "temporary file"
    assert problems["empty.txt"] == "empty file"
    assert report["ok"] is False
    with pytest.raises(FileNotFoundError):
        hygiene_scan(tmp_path / "missing")


def test_integrity_flush_aborts_on_a_changed_base(tmp_path):
    target = tmp_path / "a.txt"
    target.write_text("base")
    base_hash = hashlib.sha256(b"base").hexdigest()
    ok = integrity_flush(tmp_path, {"a.txt": {"base_hash": base_hash,
                                              "content": b"new"}})
    assert ok["ok"] is True and (tmp_path / "a.txt").read_bytes() == b"new"

    target.write_text("moved")
    conflict = integrity_flush(tmp_path, {"a.txt": {"base_hash": base_hash,
                                                    "content": b"mine"},
                                          "b.txt": {"content": b"also"}})
    assert conflict["ok"] is False
    assert conflict["written"] == []
    assert not (tmp_path / "b.txt").exists(), "a conflict must abort every write"
