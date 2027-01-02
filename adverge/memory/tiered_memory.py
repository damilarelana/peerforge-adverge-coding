"""Tiered memory with promotion and bounded demotion (Parts 72, 221).

Tiers are ordered by cost: tier 0 is hot and small, later tiers are colder and
larger. Reads promote a key after a threshold of accesses; a full tier demotes
its least-recently-used key to the next tier, and the last tier evicts. Nothing
is silently dropped without being counted.
"""
from __future__ import annotations

from collections import OrderedDict
from typing import Any, Dict, List, Optional


class TieredMemory:
    def __init__(self, capacities: List[int], *, promote_after: int = 3):
        if not capacities or any(capacity < 1 for capacity in capacities):
            raise ValueError("capacities must be a non-empty list of positives")
        if promote_after < 1:
            raise ValueError("promote_after must be >= 1")
        self.capacities = [int(capacity) for capacity in capacities]
        self.promote_after = int(promote_after)
        self.tiers: List[OrderedDict[str, Any]] = [OrderedDict() for _ in capacities]
        self.access: Dict[str, int] = {}
        self.evicted = 0
        self.promotions = 0
        self.demotions = 0

    def _place(self, key: str, value: Any, tier: int) -> None:
        tier = max(0, min(tier, len(self.tiers) - 1))
        self.tiers[tier][key] = value
        self.tiers[tier].move_to_end(key)
        self._enforce(tier)

    def _enforce(self, tier: int) -> None:
        while len(self.tiers[tier]) > self.capacities[tier]:
            key, value = self.tiers[tier].popitem(last=False)
            if tier + 1 < len(self.tiers):
                self.demotions += 1
                self.tiers[tier + 1][key] = value
                self.tiers[tier + 1].move_to_end(key)
                self._enforce(tier + 1)
            else:
                self.evicted += 1
                self.access.pop(key, None)

    def put(self, key: str, value: Any, tier: int = 0) -> None:
        for index, layer in enumerate(self.tiers):
            if key in layer:
                del layer[key]
        self.access.setdefault(key, 0)
        self._place(key, value, tier)

    def get(self, key: str, *, default: Any = None) -> Any:
        for index, layer in enumerate(self.tiers):
            if key in layer:
                value = layer[key]
                layer.move_to_end(key)
                self.access[key] = self.access.get(key, 0) + 1
                if index > 0 and self.access[key] >= self.promote_after:
                    del layer[key]
                    self.promotions += 1
                    self._place(key, value, index - 1)
                return value
        return default

    def contains(self, key: str) -> bool:
        return any(key in layer for layer in self.tiers)

    def stats(self) -> Dict[str, Any]:
        return {"tiers": [len(layer) for layer in self.tiers],
                "capacities": self.capacities, "promotions": self.promotions,
                "demotions": self.demotions, "evicted": self.evicted}