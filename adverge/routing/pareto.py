"""Pareto frontier over routes (Part 133).

A route is a point in (cost, latency, quality). One point dominates another when
it is no worse on every axis and strictly better on at least one. The frontier is
the set of undominated points, which is the honest answer to "show me the good
options": everything else is provably worse or equal on all three axes and is
removed rather than ranked into a misleading order.

Costs and latencies are minimised; quality is maximised. Ties are broken by id so
the frontier is deterministic.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

AXES = ("cost", "latency", "quality")
MAXIMISED = {"quality"}


class ParetoError(ValueError):
    """A point is malformed."""


@dataclass(frozen=True)
class Point:
    id: str
    cost: float
    latency: float = 0.0
    quality: float = 0.0

    def __post_init__(self) -> None:
        if not str(self.id).strip():
            raise ParetoError("point id is required")
        for name in AXES:
            value = getattr(self, name)
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ParetoError("point %s: %s must be numeric" % (self.id, name))
            if value < 0:
                raise ParetoError("point %s: %s must be non-negative" % (self.id, name))

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "cost": self.cost, "latency": self.latency,
                "quality": self.quality}


def dominates(left: Point, right: Point) -> bool:
    """True when ``left`` is no worse everywhere and better somewhere."""
    better = False
    for name in AXES:
        a = float(getattr(left, name))
        b = float(getattr(right, name))
        if name in MAXIMISED:
            a, b = -a, -b
        if a > b:
            return False
        if a < b:
            better = True
    return better


def frontier(points: Iterable[Point]) -> List[Point]:
    """Undominated points, sorted by cost then descending quality."""
    rows = list(points)
    kept: List[Point] = []
    for candidate in rows:
        if any(dominates(other, candidate) for other in rows if other is not candidate):
            continue
        kept.append(candidate)
    return sorted(kept, key=lambda point: (point.cost, -point.quality, point.id))


def dominated(points: Iterable[Point]) -> List[Tuple[Point, Point]]:
    """Pairs ``(loser, winner)`` for every point removed by the frontier."""
    rows = list(points)
    out: List[Tuple[Point, Point]] = []
    for candidate in rows:
        winners = [other for other in rows
                   if other is not candidate and dominates(other, candidate)]
        if winners:
            out.append((candidate, sorted(winners, key=lambda p: p.id)[0]))
    return sorted(out, key=lambda pair: pair[0].id)


def score(point: Point, *, cost_weight: float = 0.5,
          quality_weight: float = 0.4, latency_weight: float = 0.1) -> float:
    """A weighted utility for callers that must pick one point."""
    weights = (cost_weight, quality_weight, latency_weight)
    if any(weight < 0 for weight in weights):
        raise ParetoError("weights must be non-negative")
    if sum(weights) <= 0:
        raise ParetoError("weights must not sum to zero")
    total = sum(weights)
    cost_term = 1.0 / (1.0 + float(point.cost))
    latency_term = 1.0 / (1.0 + float(point.latency))
    quality_term = float(point.quality)
    return round((cost_weight * cost_term + quality_weight * quality_term
                  + latency_weight * latency_term) / total, 6)


def best(points: Iterable[Point], **weights: float) -> Optional[Point]:
    rows = list(points)
    if not rows:
        return None
    return max(rows, key=lambda point: (score(point, **weights), point.id))


def within_budget(points: Iterable[Point], budget: float) -> List[Point]:
    if budget < 0:
        raise ParetoError("budget must be non-negative")
    return [point for point in points if point.cost <= float(budget)]


def summarise(points: Iterable[Point]) -> Dict[str, Any]:
    rows = list(points)
    front = frontier(rows)
    return {"points": len(rows), "frontier": len(front),
            "dominated": len(rows) - len(front),
            "frontier_ids": [point.id for point in front],
            "cheapest": min((point.cost for point in rows), default=None),
            "best_quality": max((point.quality for point in rows), default=None)}
