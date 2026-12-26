"""Pricing (Parts 59, 125): cost arithmetic with no hidden rounding.

Prices are USD per million tokens. ``cost`` rounds to 8 decimals so two
identical calls always compare equal.
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Mapping, Optional, Tuple

from adverge.routing.models import Model, Registry


def cost(model: Model, input_tokens: int, output_tokens: int) -> float:
    if input_tokens < 0 or output_tokens < 0:
        raise ValueError("token counts must be non-negative")
    total = (input_tokens / 1e6 * model.input_per_mtok
             + output_tokens / 1e6 * model.output_per_mtok)
    return round(total, 8)


def estimate_cost(model: Model, *, chars: int, output_ratio: float = 0.25,
                  chars_per_token: float = 4.0) -> float:
    if chars < 0 or chars_per_token <= 0:
        raise ValueError("chars must be non-negative and chars_per_token positive")
    input_tokens = int(chars / chars_per_token) + 1
    output_tokens = int(input_tokens * max(0.0, output_ratio))
    return cost(model, input_tokens, output_tokens)


class PricingTable:
    def __init__(self, registry: Registry):
        self.registry = registry

    def cost_of(self, key: str, input_tokens: int, output_tokens: int) -> float:
        model = self.registry.get(key)
        if model is None:
            raise KeyError("unknown model: %s" % key)
        return cost(model, input_tokens, output_tokens)

    def cheapest(self, *, context_tokens: int = 0,
                 min_quality: float = 0.0) -> Optional[Model]:
        candidates = [model for model in self.registry.with_context(context_tokens)
                      if model.quality >= min_quality]
        if not candidates:
            return None
        return min(candidates, key=lambda model: (model.output_per_mtok,
                                                  model.input_per_mtok,
                                                  -model.quality, model.key))

    def ranked(self, *, context_tokens: int = 0) -> List[Tuple[float, Model]]:
        rows = [(estimate_cost(model, chars=context_tokens * 4), model)
                for model in self.registry.with_context(context_tokens)]
        return sorted(rows, key=lambda row: (row[0], row[1].key))

    def by_provider(self) -> Dict[str, List[str]]:
        providers: Dict[str, List[str]] = {}
        for model in self.registry.all():
            providers.setdefault(model.provider, []).append(model.model)
        return {key: sorted(value) for key, value in sorted(providers.items())}