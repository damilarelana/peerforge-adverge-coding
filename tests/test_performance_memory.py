"""Performance and memory primitives (Parts 215, 216, 123, 237, 242)."""
from __future__ import annotations

import json

import pytest

from adverge.memory.compactor import compact
from adverge.memory.lazy_loader import LazyLoader
from adverge.memory.tiered_memory import TieredMemory
from adverge.memory.trace_db import TraceDB
from adverge.memory.trigger_generator import generate as generate_triggers
from adverge.memory.async_jsonl_writer import JsonlWriter
from adverge.performance.bounded_query import QueryLimit, page
from adverge.performance.decision_cache import DecisionCache
from adverge.performance.event_loop_monitor import LoopMonitor
from adverge.performance.jitter import JitterBudget, deterministic_jitter
from adverge.performance.percentiles import histogram, percentile, slo_check, summary
from adverge.performance.pools import BoundedPool
from adverge.performance.static_alloc import ArrayPool, BufferFull, StaticBuffer


def test_percentiles_interpolate_and_summarise():
    values = list(range(1, 101))
    assert percentile(values, 50) == pytest.approx(50.5)
    assert percentile(values, 95) == pytest.approx(95.05, abs=0.01)
    assert summary(values)["count"] == 100
    assert slo_check(values, quantile=95, target_ms=100)["ok"] is True
    assert slo_check(values, quantile=99, target_ms=50)["ok"] is False
    with pytest.raises(ValueError):
        percentile([], 50)
    assert histogram([1, 2, 25], bucket=10)["20-30"] == 1


def test_pool_is_fifo_and_bounded():
    counter = {"n": 0}

    def factory():
        counter["n"] += 1
        return {"id": counter["n"]}

    pool = BoundedPool(factory, max_size=2)
    first, second = pool.acquire(), pool.acquire()
    assert (first["id"], second["id"]) == (1, 2)
    assert pool.acquire() is None  # exhausted, no growth
    pool.release(first)
    again = pool.acquire()
    assert again is first  # FIFO return order
    pool.release(second)
    stats = pool.stats()
    assert stats["max_size"] == 2 and stats["free"] == 1


def test_bounded_query_pages_and_truncates():
    rows = list(range(250))
    first = page(rows, page_size=10, max_rows=100)
    assert first["rows"] == list(range(10)) and first["next_cursor"]
    assert first["truncated"] is True
    second = page(rows, page_size=10, max_rows=100, cursor=first["next_cursor"])
    assert second["rows"][0] == 10
    with pytest.raises(QueryLimit):
        page(rows, page_size=0)
    with pytest.raises(QueryLimit):
        page(rows, page_size=10, max_rows=5)
    with pytest.raises(QueryLimit):
        page(rows, cursor="not-a-cursor")


def test_event_loop_monitor_alerts_on_consecutive_lag():
    monitor = LoopMonitor(expected_interval_ms=50, threshold_ms=200,
                          consecutive=2, clock=lambda: 0)
    assert monitor.tick(now=0)["alert"] is False
    assert monitor.tick(now=0.3)["alert"] is False
    assert monitor.tick(now=1.0)["alert"] is True
    assert monitor.stats()["max_lag_ms"] >= 200


def test_jitter_budget_and_stability():
    assert deterministic_jitter("abc") == deterministic_jitter("abc")
    assert 0 <= deterministic_jitter("abc", span_ms=10) < 10
    budget = JitterBudget(max_per_window=2, window_seconds=1.0)
    assert budget.allow(0.0)["allowed"] is True
    assert budget.allow(0.1)["allowed"] is True
    assert budget.allow(0.2)["allowed"] is False
    assert budget.allow(1.5)["allowed"] is True
    assert budget.stats()["deferred"] == 1


def test_static_buffer_and_array_pool():
    buffer = StaticBuffer(8)
    buffer.write(b"abcd")
    assert buffer.read() == b"abcd" and buffer.free == 4
    with pytest.raises(BufferFull):
        buffer.write(b"12345")
    buffer.reset()
    assert buffer.read() == b""

    pool = ArrayPool(slot_size=4, count=1)
    slot = pool.acquire()
    slot[0:2] = b"xy"
    assert pool.acquire() is None
    pool.release(slot)
    assert pool.stats()["in_use"] == 0


def test_decision_cache_expiry_and_lru():
    now = {"t": 0.0}
    cache = DecisionCache(max_entries=2, ttl_seconds=10,
                          clock=lambda: now["t"])
    cache.put({"x": 1}, "one")
    assert cache.get({"x": 1}) == "one"
    assert cache.get({"x": 2}) is None
    cache.put({"x": 3}, "three")
    cache.put({"x": 4}, "four")  # evicts the LRU entry
    assert cache.stats()["evictions"] == 1
    now["t"] = 100
    assert cache.get({"x": 4}) is None
    assert cache.stats()["hit_rate"] >= 0.0


def test_tiered_memory_promotes_and_demotes():
    memory = TieredMemory([1, 2], promote_after=2)
    memory.put("a", "A", 0)
    memory.put("b", "B", 0)  # demotes a to tier 1
    assert memory.stats()["demotions"] == 1
    assert memory.get("a") == "A"
    assert memory.get("a") == "A"
    assert memory.stats()["promotions"] >= 1
    assert memory.get("missing", default="none") == "none"
    assert memory.contains("b") is True


def test_lazy_loader_caches_success_only():
    calls = {"n": 0}

    def loader():
        calls["n"] += 1
        return calls["n"]

    lazy = LazyLoader({"x": loader})
    assert lazy.get("x") == 1
    assert lazy.get("x") == 1
    assert calls["n"] == 1
    failing = LazyLoader({"bad": lambda: (_ for _ in ()).throw(RuntimeError("boom"))})
    with pytest.raises(RuntimeError):
        failing.get("bad")
    with pytest.raises(RuntimeError):
        failing.get("bad")  # failure not cached
    assert lazy.loaded() == ["x"]


def test_jsonl_writer_flushes_atomically(tmp_path):
    path = tmp_path / "events.jsonl"
    writer = JsonlWriter(path, flush_every=2)
    writer.write({"a": 1})
    assert not path.exists()
    writer.write({"a": 2})
    assert path.exists()
    writer.close()
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert rows == [{"a": 1}, {"a": 2}]
    assert writer.stats()["written"] == 2


def test_compactor_keeps_recent_and_summarises_rest():
    entries = [{"id": "e%d" % index, "text": "detail %d. more" % index,
                "relevance": 0.1}
               for index in range(10)]
    entries[-1]["relevance"] = 0.99
    result = compact(entries, max_tokens=400, keep_recent=3, keep_top=2)
    assert "e9" in result.kept
    assert result.dropped
    assert "Compacted" in result.text
    assert result.summary_lines == len(result.dropped)
    with pytest.raises(ValueError):
        compact(entries, max_tokens=4)


def test_trigger_generator_is_deterministic():
    triggers = generate_triggers("Fix the flaky retry with timeout; add tests.")
    names = [trigger.name for trigger in triggers]
    assert "retry_policy" in names and "testing" in names
    assert triggers == generate_triggers("Fix the flaky retry with timeout; add tests.")
    assert generate_triggers("paint the shed") == []


def test_trace_db_bounded_roundtrip(tmp_path):
    db = TraceDB(tmp_path / "traces.db")
    db.insert("t1", "graph", {"node": "START"})
    db.insert("t1", "graph", {"node": "INGESTION"})
    db.insert("t1", "cost", {"usd": 0.1})
    assert db.count("t1") == 3
    rows = db.query("t1", limit=2)
    assert [row["seq"] for row in rows] == [1, 2]
    assert db.query("t1", kind="cost")[0]["payload"]["usd"] == 0.1
    db.close()