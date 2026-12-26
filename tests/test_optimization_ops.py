"""Timers, pools, benchmarks, caches, splitting, and transfer budgets."""
from __future__ import annotations

import pytest

from adverge.optimization.arena_allocator import Arena
from adverge.optimization.benchmark import run as bench
from adverge.optimization.cache_optimizer import recommend, simulate
from adverge.optimization.cpu_phase_timer import PhaseTimer
from adverge.optimization.memory_optimizer import Item, select
from adverge.optimization.profiler import profile
from adverge.optimization.split_engine import merge, split
from adverge.optimization.state_cache import StateCache
from adverge.optimization.transfer_discipline import TransferBudget


def test_phase_timer_reports_measured_shares():
    now = {"value": 0.0}

    def clock() -> float:
        return now["value"]

    timer = PhaseTimer(clock=clock)
    with timer.phase("generate"):
        now["value"] += 1.0
    with timer.phase("verify"):
        now["value"] += 3.0
    report = timer.report()
    assert report["total_seconds"] == 4.0
    assert report["slowest"]["phase"] == "verify"
    verify = next(row for row in report["phases"] if row["phase"] == "verify")
    assert verify["share"] == 0.75
    with pytest.raises(ValueError):
        with timer.phase(""):
            pass


def test_arena_is_bounded_and_reuses_slots():
    arena = Arena(capacity=2)
    first = arena.acquire()
    second = arena.acquire()
    assert arena.acquire() is None
    assert arena.stats()["exhaustions"] == 1
    arena.release(first)
    assert arena.acquire() is first
    arena.release(second)
    assert arena.stats()["in_use"] == 1
    with pytest.raises(ValueError):
        Arena(capacity=0)


def test_benchmark_requires_iterations_and_reports_percentiles():
    with pytest.raises(ValueError):
        bench(lambda: None, iterations=0)
    result = bench(lambda: sum(range(100)), iterations=5, warmup=1)
    assert result.iterations == 5
    assert result.p50_seconds <= result.p95_seconds <= result.max_seconds
    assert result.total_seconds >= result.max_seconds
    assert result.as_dict()["iterations"] == 5


def test_profiler_returns_top_functions_from_the_run():
    def work() -> int:
        return sum(index * index for index in range(50))

    report = profile(work)
    assert report.ok is True and report.value == sum(i * i for i in range(50))
    assert report.top and report.top[0]["calls"] >= 1
    broken = profile(lambda: 1 / 0)
    assert broken.ok is False and "ZeroDivision" in broken.error
    with pytest.raises(ValueError):
        profile(work, limit=0)


def test_cache_policy_comparison_reports_a_winner():
    trace = ["a", "a", "a", "b", "c", "a", "a"]
    lru = simulate(trace, capacity=2, policy="lru")
    lfu = simulate(trace, capacity=2, policy="lfu")
    assert lru["hits"] + lru["misses"] == len(trace)
    report = recommend(trace, capacity=2)
    assert report["winner"] in ("lru", "lfu", "tie")
    assert simulate(["a", "b", "a"], capacity=5, policy="lru")["hit_rate"] == 0.3333
    with pytest.raises(ValueError):
        simulate(trace, capacity=0, policy="lru")


def test_memory_selection_uses_value_density():
    items = [Item("big", 100, 10), Item("small", 10, 5), Item("mid", 50, 25)]
    report = select(items, budget_bytes=60)
    assert report["chosen"] == ["mid", "small"]
    assert report["spent_bytes"] == 60
    assert select(items, budget_bytes=5)["skipped"]
    with pytest.raises(ValueError):
        Item("bad", 0, 1)


def test_state_cache_invalidates_on_version_bump():
    cache = StateCache()
    cache.put("k", "v1")
    assert cache.get("k") == "v1"
    cache.bump()
    assert cache.get("k") is None
    assert cache.stats()["misses"] == 1
    cache.put("k", "v2")
    assert cache.get("k") == "v2"
    with pytest.raises(ValueError):
        cache.bump(0)
    with pytest.raises(ValueError):
        cache.put("", 1)


def test_split_and_merge_preserve_order():
    shards = split(list(range(7)), size=3)
    assert [len(shard.items) for shard in shards] == [3, 3, 1]
    merged = merge(shards, {0: [0, 1, 2], 1: [3, 4, 5], 2: [6]})
    assert merged["merged"] == list(range(7))
    with pytest.raises(ValueError):
        merge(shards, {0: [0]})
    with pytest.raises(ValueError):
        split([1], size=0)


def test_transfer_budget_refuses_before_sending():
    budget = TransferBudget(per_call_bytes=10, total_bytes=25)
    assert budget.check(10)["allowed"] is True
    assert budget.check(11)["reason"] == "exceeds per-call limit"
    budget.commit(10)
    budget.commit(10)
    refused = budget.check(10)
    assert refused["allowed"] is False
    assert refused["reason"] == "exceeds total budget"
    assert budget.check(5)["allowed"] is True
    with pytest.raises(ValueError):
        TransferBudget(per_call_bytes=30, total_bytes=20)
