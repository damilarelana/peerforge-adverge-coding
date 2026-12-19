"""Routing overrides, history, state, support adjustment, discovery."""
from __future__ import annotations

import pytest

from adverge.routing.history_rows import to_rows
from adverge.routing.model_discovery import Discovery
from adverge.routing.override import Override, apply
from adverge.routing.overrides import merge
from adverge.routing.state_history import StateHistory
from adverge.routing.support_adjusted import adjusted, rank


def test_override_rejects_unknown_provider():
    report = apply([Override("opencode", "p1"), Override("opencode", "ghost")], {"p1"})
    assert list(report["overrides"]) == ["opencode"]
    assert report["problems"][0]["problem"] == "unknown provider 'ghost'"
    assert apply([Override("opencode", "p1"), Override("opencode", "p1")], {"p1"})["ok"] is False


def test_override_merge_records_replacements():
    report = merge([{"harness": "opencode", "provider": "p1"},
                    {"harness": "opencode", "provider": "p2"}])
    assert report["mappings"]["opencode"]["provider"] == "p2"
    assert report["history"][0]["from"] == "p1"


def test_history_rows_drop_invalid_entries():
    report = to_rows([{"harness": "opencode", "provider": "p1", "ts": "2026-01-01"},
                      {"harness": "opencode", "ts": "2026-01-02"}])
    assert report["count"] == 1
    assert report["invalid"][0]["missing"] == ["provider"]


def test_state_history_answers_what_was_in_force():
    history = StateHistory()
    history.record({"opencode": "p1"}, ts="2026-01-01")
    history.record({"opencode": "p2"}, ts="2026-02-01")
    assert history.at("2026-01-15")["mapping"] == {"opencode": "p1"}
    assert history.at("2025-12-01") is None
    assert history.latest()["version"] == 2
    assert StateHistory().latest() is None


def test_support_adjustment_shrinks_small_samples():
    lucky = adjusted(1, 1)
    solid = adjusted(90, 100)
    assert solid > lucky
    assert rank({"a": {"successes": 1, "attempts": 1},
                 "b": {"successes": 90, "attempts": 100}})["best"] == "b"
    with pytest.raises(ValueError):
        adjusted(2, 1)


def test_discovery_cache_expires_and_keeps_empty_results():
    cache = Discovery(ttl_seconds=10)
    cache.store("p1", ["m1", "m1"], now=100)
    assert cache.get("p1", now=105)["models"] == ["m1"]
    assert cache.get("p1", now=111) is None
    cache.store("p2", [], now=200)
    assert cache.get("p2", now=201) == {"models": [], "at": 200}
