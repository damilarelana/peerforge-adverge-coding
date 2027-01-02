"""Cache, model registry, and Pareto frontier tests (Parts 59, 119, 133)."""
from __future__ import annotations

import pytest

from adverge.performance.cache import TTLCache, cache_key, memoize
from adverge.routing.pareto import (ParetoError, Point, best, dominates,
                                    dominated, frontier, score, summarise,
                                    within_budget)
from adverge.routing.registry import (RegistryError, apply_overrides,
                                      build_registry, provider_matrix,
                                      validate_rows)

ROWS = [
    {"provider": "deepseek", "model": "flash", "input_per_mtok": 0.14,
     "output_per_mtok": 0.28, "quality": 0.7, "context_window": 128000},
    {"provider": "deepseek", "model": "pro", "input_per_mtok": 0.55,
     "output_per_mtok": 2.19, "quality": 0.9, "context_window": 64000},
]


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


# ------------------------------------------------------------------ cache
def test_cache_hit_miss_and_expiry():
    clock = Clock()
    cache = TTLCache(max_entries=4, ttl_seconds=10, clock=clock)
    cache.set("k", "v")
    assert cache.get("k") == "v"
    assert cache.get("missing", "fallback") == "fallback"
    assert cache.stats.hits == 1
    assert cache.stats.misses == 1
    clock.now = 11
    assert cache.get("k") is None
    assert cache.stats.expirations == 1


def test_cache_evicts_oldest_when_full():
    cache = TTLCache(max_entries=2, ttl_seconds=100, clock=Clock())
    cache.set("a", 1)
    cache.set("b", 2)
    cache.set("c", 3)
    assert len(cache) == 2
    assert cache.stats.evictions == 1
    assert cache.get("a") is None
    assert cache.get("c") == 3


def test_get_or_compute_runs_once():
    cache = TTLCache(max_entries=4, ttl_seconds=100, clock=Clock())
    calls = []

    def compute():
        calls.append(1)
        return 42

    assert cache.get_or_compute("k", compute) == 42
    assert cache.get_or_compute("k", compute) == 42
    assert len(calls) == 1


def test_memoize_decorator_uses_cache():
    cache = TTLCache(max_entries=8, ttl_seconds=100, clock=Clock())
    calls = []

    @memoize(cache)
    def add(a, b):
        calls.append((a, b))
        return a + b

    assert add(1, 2) == 3
    assert add(1, 2) == 3
    assert calls == [(1, 2)]
    assert cache.stats.hits == 1


def test_cache_purge_and_invalidate():
    clock = Clock()
    cache = TTLCache(max_entries=8, ttl_seconds=5, clock=clock)
    cache.set("a", 1)
    cache.set("b", 2)
    assert cache.invalidate("a") is True
    assert cache.invalidate("a") is False
    clock.now = 6
    assert cache.purge_expired() == 1
    assert len(cache) == 0
    cache.set("c", 3)
    cache.clear()
    assert len(cache) == 0


def test_cache_validates_configuration():
    with pytest.raises(ValueError):
        TTLCache(max_entries=0)
    with pytest.raises(ValueError):
        TTLCache(ttl_seconds=0)
    cache = TTLCache(max_entries=2, ttl_seconds=1, clock=Clock())
    with pytest.raises(ValueError):
        cache.set("k", 1, ttl_seconds=0)
    with pytest.raises(TypeError):
        cache.get_or_compute("k")


def test_cache_key_is_stable_across_key_order():
    assert cache_key({"b": 1, "a": 2}) == cache_key({"a": 2, "b": 1})


# --------------------------------------------------------------- registry
def test_registry_validation_reports_every_problem():
    report = validate_rows([
        {"provider": "deepseek", "model": "flash",
         "input_per_mtok": -1, "quality": 2.0},
        {"model": "missing-provider"},
        {"provider": "deepseek", "model": "flash"},
    ])
    problems = [row["problem"] for row in report.problems]
    assert report.ok is False
    assert "negative price" in problems
    assert "missing keys" in problems
    assert "duplicate key" in problems
    assert "quality out of range" in problems


def test_registry_rejects_empty_and_invalid_sets():
    assert validate_rows([]).ok is False
    with pytest.raises(RegistryError):
        build_registry([{"provider": "x"}])
    registry = build_registry(ROWS)
    assert [model.key for model in registry.enabled()] == [
        "deepseek/flash", "deepseek/pro"]


def test_registry_overrides_do_not_mutate_the_source():
    registry = build_registry(ROWS)
    updated, findings = apply_overrides(registry, {
        "deepseek/flash": {"enabled": False},
        "ghost/model": {"enabled": False},
        "deepseek/pro": {"nonsense": 1},
    })
    assert updated.get("deepseek/flash").enabled is False
    assert registry.get("deepseek/flash").enabled is True
    keys = {(row["key"], row["problem"]) for row in findings}
    assert ("ghost/model", "override names an undeclared model") in keys
    assert ("deepseek/pro", "unknown override field") in keys


def test_provider_matrix_is_sorted():
    matrix = provider_matrix(build_registry(ROWS))
    assert list(matrix) == ["deepseek"]
    assert [row["model"] for row in matrix["deepseek"]] == ["flash", "pro"]


# ----------------------------------------------------------------- pareto
def test_dominance_requires_no_worse_and_one_better():
    cheap = Point("cheap", cost=0.1, latency=10, quality=0.5)
    bad = Point("bad", cost=0.2, latency=10, quality=0.5)
    assert dominates(cheap, bad) is True
    assert dominates(bad, cheap) is False
    equal = Point("equal", cost=0.1, latency=10, quality=0.5)
    assert dominates(cheap, equal) is False


def test_frontier_keeps_only_undominated_points():
    points = [Point("cheap", 0.1, 100, 0.5), Point("mid", 0.3, 50, 0.7),
              Point("pricey", 1.0, 20, 0.9), Point("bad", 2.0, 200, 0.2)]
    assert [point.id for point in frontier(points)] == ["cheap", "mid", "pricey"]
    losers = {row[0].id: row[1].id for row in dominated(points)}
    assert losers == {"bad": "cheap"}
    summary = summarise(points)
    assert summary["dominated"] == 1
    assert summary["frontier_ids"] == ["cheap", "mid", "pricey"]


def test_score_and_best():
    points = [Point("cheap", 0.1, 100, 0.5), Point("mid", 0.3, 50, 0.7)]
    assert score(points[0]) != score(points[1])
    assert best(points) is not None
    assert best([]) is None
    with pytest.raises(ParetoError):
        score(points[0], cost_weight=-1)
    with pytest.raises(ParetoError):
        score(points[0], cost_weight=0, quality_weight=0, latency_weight=0)


def test_point_and_budget_validation():
    with pytest.raises(ParetoError):
        Point("", 1, 1, 1)
    with pytest.raises(ParetoError):
        Point("x", -1, 1, 1)
    with pytest.raises(ParetoError):
        Point("x", "cheap", 1, 1)
    points = [Point("a", 0.2), Point("b", 0.8)]
    assert [p.id for p in within_budget(points, 0.5)] == ["a"]
    with pytest.raises(ParetoError):
        within_budget(points, -1)
