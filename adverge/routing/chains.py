"""Fallback chains (Part 59): ordered routes, no silent substitution.

A chain is a list of model keys in preference order. Resolution walks the chain
and skips unhealthy routes; if every route is unhealthy the chain raises. It
never falls back to a model that was not declared in the chain.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional

from adverge.routing.health import HealthBoard
from adverge.routing.models import Registry


class ChainError(RuntimeError):
    """The chain has no usable member."""


@dataclass(frozen=True)
class Chain:
    name: str
    routes: tuple[str, ...]
    purpose: str = ""

    @classmethod
    def from_row(cls, row: Dict) -> "Chain":
        routes = tuple(str(route) for route in row.get("routes", []))
        if not routes:
            raise ValueError("chain %r has no routes" % row.get("name"))
        return cls(str(row["name"]), routes, str(row.get("purpose", "")))

    def resolve(self, registry: Registry, health: HealthBoard) -> str:
        unknown = [route for route in self.routes if registry.get(route) is None]
        if unknown:
            raise ChainError("chain %s names unknown routes: %s"
                             % (self.name, unknown))
        for route in self.routes:
            if registry.get(route).enabled and health.allows(route):
                return route
        raise ChainError("chain %s has no healthy route" % self.name)


class ChainSet:
    def __init__(self, chains: Iterable[Chain] = ()):
        self._chains: Dict[str, Chain] = {chain.name: chain for chain in chains}

    @classmethod
    def from_rows(cls, rows: Iterable[Dict]) -> "ChainSet":
        return cls(Chain.from_row(row) for row in rows)

    def get(self, name: str) -> Optional[Chain]:
        return self._chains.get(name)

    def names(self) -> List[str]:
        return sorted(self._chains)

    def resolve(self, name: str, registry: Registry, health: HealthBoard) -> str:
        chain = self.get(name)
        if chain is None:
            raise ChainError("unknown chain: %s" % name)
        return chain.resolve(registry, health)