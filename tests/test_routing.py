"""Cost-aware routing: registry, pricing, breakers, chains (Parts 59/125)."""
from __future__ import annotations

import pytest

from adverge.routing.chains import Chain, ChainError, ChainSet
from adverge.routing.core import NoRoute, Router
from adverge.routing.health import CLOSED, HALF_OPEN, OPEN, HealthBoard
from adverge.routing.models import Model, Registry
from adverge.routing.pricing import PricingTable, cost, estimate_cost

ROWS = [
    {"provider": "deepseek", "model": "flash", "input_per_mtok": 0.14,
     "output_per_mtok": 0.28, "quality": 0.7, "context_window": 128000},
    {"provider": "deepseek", "model": "pro", "input_per_mtok": 0.55,
     "output_per_mtok": 2.19, "quality": 0.9, "context_window": 64000},
    {"provider": "other", "model": "tiny", "input_per_mtok": 0.01,
     "output_per_mtok": 0.02, "quality": 0.3, "context_window": 8000},
]


def registry() -> Registry:
    return Registry.from_rows(ROWS)


def test_model_validation():
    with pytest.raises(ValueError):
        Model("", "x", 0.1, 0.1)
    with pytest.raises(ValueError):
        Model("p", "m", -1, 0.1)
    with pytest.raises(ValueError):
        Model("p", "m", 0.1, 0.1, quality=2.0)


def test_cost_arithmetic_is_exact_and_ordered():
    flash = registry().get("deepseek/flash")
    assert cost(flash, 1_000_000, 0) == pytest.approx(0.14)
    assert cost(flash, 0, 1_000_000) == pytest.approx(0.28)
    assert estimate_cost(flash, chars=4000) > 0
    with pytest.raises(ValueError):
        cost(flash, -1, 0)


def test_router_prefers_cheapest_healthy():
    router = Router(registry())
    decision = router.choose(context_tokens=1000)
    assert decision.model.key == "other/tiny"
    decision = router.choose(context_tokens=1000, min_quality=0.6)
    assert decision.model.key == "deepseek/flash"
    with pytest.raises(NoRoute):
        router.choose(context_tokens=1_000_000)


def test_breaker_opens_and_half_opens():
    board = HealthBoard(threshold=2, cooldown_seconds=30)
    board.record("m", False, now=0)
    assert board.allows("m", now=0)
    board.record("m", False, now=1)
    assert not board.allows("m", now=2)
    assert board.breaker("m").state == OPEN
    assert board.allows("m", now=40)
    assert board.breaker("m").state == HALF_OPEN
    board.record("m", True, now=41)
    assert board.breaker("m").state == CLOSED


def test_router_skips_open_breaker():
    import time
    router = Router(registry(), health=HealthBoard(threshold=1,
                                                   cooldown_seconds=3600))
    router.record("other/tiny", False, now=time.time())
    decision = router.choose(context_tokens=1000, min_quality=0.0)
    assert decision.model.key != "other/tiny"


def test_chain_falls_back_only_within_the_chain():
    chains = ChainSet.from_rows([
        {"name": "fast", "routes": ["deepseek/flash", "deepseek/pro"]},
        {"name": "strict", "routes": ["deepseek/pro"]},
    ])
    import time
    health = HealthBoard(threshold=1, cooldown_seconds=3600)
    assert chains.resolve("fast", registry(), health) == "deepseek/flash"
    health.record("deepseek/flash", False, now=time.time())
    assert chains.resolve("fast", registry(), health) == "deepseek/pro"
    health.record("deepseek/pro", False, now=time.time())
    with pytest.raises(ChainError):
        chains.resolve("fast", registry(), health)
    with pytest.raises(ChainError):
        chains.resolve("missing", registry(), health)
    with pytest.raises(ChainError):
        Chain("bad", ("unknown/model",)).resolve(registry(), health)
    assert chains.names() == ["fast", "strict"]