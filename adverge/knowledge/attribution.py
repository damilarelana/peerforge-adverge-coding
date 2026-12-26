"""Outcome attribution (Part 345).

Given counted evidence (failures by category, passes by check), attribution
reports each contributor's share of the outcome and refuses to attribute when
there is no evidence. Shares are computed from counts, not from weights a
caller asserts.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, Mapping


@dataclass(frozen=True)
class Contribution:
    name: str
    count: int
    share: float

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "count": self.count, "share": self.share}


class AttributionError(ValueError):
    """There is no evidence to attribute."""


def attribute(counts: Mapping[str, int], *, minimum: int = 1) -> Dict[str, Any]:
    rows = [(str(name), int(count)) for name, count in counts.items()
            if int(count) >= minimum]
    total = sum(count for _, count in rows)
    if total <= 0:
        raise AttributionError("no evidence to attribute")
    contributions = [Contribution(name, count, round(count / total, 4))
                     for name, count in sorted(rows, key=lambda row: (-row[1], row[0]))]
    return {"total": total, "contributions": contributions,
            "top": contributions[0].name,
            "concentration": round(contributions[0].share, 4),
            "observed": True}


def from_failures(categories: Iterable[str]) -> Dict[str, Any]:
    counts: Dict[str, int] = {}
    for category in categories:
        counts[str(category)] = counts.get(str(category), 0) + 1
    return attribute(counts)


def unexplained(report: Mapping[str, Any], *, threshold: float = 0.5) -> bool:
    """True when one contributor dominates (the attribution explains little)."""
    return float(report.get("concentration", 0.0)) >= float(threshold)
