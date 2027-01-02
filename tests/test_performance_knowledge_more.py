"""Parallel/chunked/cache performance primitives and knowledge collectors."""
from __future__ import annotations

import os

import pytest

from adverge.competence.locking import SingleInstanceLock
from adverge.competence.self_consistency import agreed, consensus
from adverge.knowledge.attribution import (AttributionError, attribute,
                                           from_failures, unexplained)
from adverge.knowledge.blind_spot import BlindSpot, BlindSpotRegistry
from adverge.knowledge.collector import ObservationCollector
from adverge.knowledge.scaffolding import build, render
from adverge.performance.analytical_replica import batch_seconds, estimate
from adverge.performance.chunked_streams import chunks, collect, metadata, split
from adverge.performance.parallel import map_bounded, pmap
from adverge.performance.prefetch import Prefetcher
from adverge.performance.semantic_cache import SemanticCache, similarity


def test_parallel_map_keeps_order_and_reports_failures():
    result = map_bounded(lambda n: n * 2, [3, 1, 2], workers=2)
    assert result.ok is True
    assert result.values() == [6, 2, 4]
    broken = map_bounded(lambda n: 1 // n if n == 0 else n, [1, 0, 3], workers=2)
    assert broken.ok is False
    assert broken.failures()[0].index == 1
    assert "ZeroDivision" in broken.failures()[0].error
    assert broken.values()[2] == 3
    with pytest.raises(RuntimeError):
        pmap(lambda n: 1 // n, [0])
    assert map_bounded(lambda n: n, [], workers=99).as_dict()["workers"] == 16


def test_chunked_streams_split_and_reassemble():
    payload = b"x" * 10
    rows = list(chunks(payload, size=4))
    assert [row.size for row in rows] == [4, 4, 2]
    assert rows[-1].final is True and rows[0].final is False
    assert collect(rows) == payload
    assert split("hello", size=2) == [b"he", b"ll", b"o"]
    assert list(chunks("", size=4))[0].final is True
    stats = metadata(chunks(payload, size=4))
    assert stats["count"] == 3 and stats["bytes"] == 10 and stats["final_seen"]
    with pytest.raises(ValueError):
        collect([rows[0], rows[2]])
    with pytest.raises(ValueError):
        list(chunks(payload, size=0))


def test_semantic_cache_requires_the_threshold():
    cache = SemanticCache(threshold=0.9, max_entries=4, ttl_seconds=60,
                          clock=lambda: 0)
    cache.put("parse the json config", "A")
    hit = cache.get("parse the json config")
    assert hit == ("A", 1.0)
    assert cache.get("something else entirely") is None
    assert similarity("", "x") == 0.0
    stats = cache.stats()
    assert stats["hits"] == 1 and stats["misses"] == 1
    with pytest.raises(ValueError):
        SemanticCache(threshold=0)


def test_prefetch_counts_its_own_guesses():
    prefetcher = Prefetcher(budget=2)
    prefetcher.observe("a")
    prefetcher.observe("b")
    prefetcher.observe("c")
    queue = prefetcher.fill()
    assert len(queue) == 2
    prefetcher.observe(queue[0], prefetched=True)
    stats = prefetcher.stats()
    assert stats["hits"] == 1 and stats["prefetched"] == 2
    with pytest.raises(ValueError):
        Prefetcher(budget=0)


def test_analytical_estimate_is_labelled_derived():
    memory_bound = estimate(bytes_moved=1e9, operations=1, bandwidth_gbps=1.0,
                            peak_tflops=1000.0)
    assert memory_bound.bound == "memory"
    assert memory_bound.provenance == "derived"
    compute_bound = estimate(bytes_moved=1, operations=1e12, bandwidth_gbps=1000.0,
                             peak_tflops=1.0)
    assert compute_bound.bound == "compute"
    assert batch_seconds(memory_bound, 4, concurrency=2) == pytest.approx(
        memory_bound.seconds * 2)
    with pytest.raises(ValueError):
        estimate(bytes_moved=-1, operations=0, bandwidth_gbps=1, peak_tflops=1)


def test_attribution_reports_shares_from_counts():
    report = attribute({"tests": 6, "coverage": 3, "cost": 1})
    assert report["total"] == 10
    assert report["top"] == "tests"
    assert report["contributions"][0].share == 0.6
    assert unexplained(report) is True
    spread = attribute({"a": 1, "b": 1, "c": 1, "d": 1})
    assert unexplained(spread) is False
    assert from_failures(["timeout", "timeout", "parse"])["top"] == "timeout"
    with pytest.raises(AttributionError):
        attribute({})
    with pytest.raises(AttributionError):
        attribute({"x": 0})


def test_scaffolding_uses_the_task_words():
    task = ("Build a JSON config loader\n"
            "- read the file\n"
            "- it must reject invalid JSON\n"
            "- run the tests\n")
    scaffold = build(task)
    assert scaffold.goal == "Build a JSON config loader"
    assert scaffold.steps == ["read the file", "run the tests"]
    assert scaffold.acceptance and "reject invalid JSON" in scaffold.acceptance[0]
    assert build(task).fingerprint == scaffold.fingerprint
    rendered = render(scaffold)
    assert "## Steps" in rendered and "## Acceptance" in rendered
    with pytest.raises(ValueError):
        build("")


def test_blind_spot_registry_closes_with_a_reason(tmp_path):
    registry = BlindSpotRegistry(tmp_path / "spots.jsonl")
    registry.add(BlindSpot("BS-1", "spec-gap", "high", "no invariant for X"))
    assert registry.summary()["open"] == 1
    closed = registry.close("BS-1", "covered by INV-9", reference="INV-9")
    assert closed["status"] == "closed"
    assert registry.summary()["by_status"]["closed"] == 1
    with pytest.raises(ValueError):
        registry.add(BlindSpot("BS-1", "spec-gap", "high", "duplicate"))
    with pytest.raises(ValueError):
        registry.close("BS-1", "again")
    with pytest.raises(ValueError):
        registry.close("BS-2", "no such id")
    with pytest.raises(ValueError):
        BlindSpot("BS-3", "invented", "high", "x")


def test_collector_deduplicates_by_content(tmp_path):
    collector = ObservationCollector(tmp_path / "obs.jsonl", flush_every=2)
    assert collector.add({"event": "started"}) is True
    assert collector.add({"event": "started"}) is False
    assert collector.add({"event": "finished"}) is True
    assert collector.rows(), "flush_every=2 should have written"
    assert collector.stats()["duplicates"] == 1
    assert len(collector.rows()) == 2


def test_self_consistency_does_not_break_ties():
    result = consensus(["a", "a", "b"])
    assert result.answer == "a" and result.agreement == pytest.approx(0.6667, abs=1e-3)
    tie = consensus(["a", "b"])
    assert tie.tied is True and tie.answer is None
    ok, report = agreed(["a", "a", "a", "b"], minimum=0.7)
    assert ok is True and report.agreement == 0.75
    strict, _ = agreed(["a", "a", "a", "b"])
    assert strict is False
    assert consensus([]).as_dict()["total"] == 0


def test_single_instance_lock_refuses_a_live_owner(tmp_path):
    lock = SingleInstanceLock(tmp_path / "app.lock")
    first = lock.acquire(pid=os.getpid())
    assert first.acquired is True
    second = SingleInstanceLock(tmp_path / "app.lock").acquire(pid=os.getpid() + 1)
    assert second.acquired is False
    assert "running" in second.reason
    assert lock.release() is True
    assert lock.release() is False
    reclaimed = SingleInstanceLock(tmp_path / "app.lock").acquire()
    assert reclaimed.acquired is True
