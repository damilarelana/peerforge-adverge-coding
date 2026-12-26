"""Cost-aware router (Parts 59, 125).

Selection is a pure function of registry, pricing, and health: filter disabled
and unhealthy routes, filter by context and quality floor, then choose the
cheapest by expected output price (the dominant term), breaking ties by input
price, quality, and key. The router records the outcome so the breaker learns.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional

from adverge.routing.health import HealthBoard
from adverge.routing.models import Model, Registry
from adverge.routing.pricing import PricingTable


class NoRoute(RuntimeError):
    """No route satisfies the request; the caller must not invent one."""


@dataclass
class RouteDecision:
    model: Model
    reason: str
    considered: int
    rejected: List[str]

    def as_dict(self) -> Dict[str, Any]:
        return {"model": self.model.key, "reason": self.reason,
                "considered": self.considered, "rejected": self.rejected}


class Router:
    def __init__(self, registry: Registry, *, health: Optional[HealthBoard] = None,
                 pricing: Optional[PricingTable] = None):
        self.registry = registry
        self.health = health or HealthBoard()
        self.pricing = pricing or PricingTable(registry)

    def choose(self, *, context_tokens: int = 0, min_quality: float = 0.0,
               allow: Optional[List[str]] = None) -> RouteDecision:
        rejected: List[str] = []
        candidates = []
        for model in self.registry.all():
            if not model.enabled:
                rejected.append("%s: disabled" % model.key)
                continue
            if allow is not None and model.key not in allow:
                rejected.append("%s: not allowed" % model.key)
                continue
            if model.context_window < context_tokens:
                rejected.append("%s: context %d < %d"
                                % (model.key, model.context_window, context_tokens))
                continue
            if model.quality < min_quality:
                rejected.append("%s: quality %.2f < %.2f"
                                % (model.key, model.quality, min_quality))
                continue
            if not self.health.allows(model.key):
                rejected.append("%s: breaker open" % model.key)
                continue
            candidates.append(model)
        if not candidates:
            raise NoRoute("no route for context=%d min_quality=%.2f; rejected: %s"
                          % (context_tokens, min_quality, "; ".join(rejected) or "none"))
        winner = min(candidates, key=lambda model: (
            model.output_per_mtok, model.input_per_mtok, -model.quality, model.key))
        return RouteDecision(winner, "cheapest healthy route",
                             len(candidates), rejected)

    def record(self, key: str, ok: bool, *, now: Optional[float] = None) -> None:
        self.health.record(key, ok, now=now)

    def status(self) -> Dict[str, Any]:
        return {"models": [model.key for model in self.registry.all()],
                "health": self.health.snapshot(),
                "by_provider": self.pricing.by_provider()}