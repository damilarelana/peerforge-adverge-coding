"""Value-of-information router (Part 60, Part 244).

Ask the question that is worth its cost. For each candidate the expected value
is `prior_uncertainty * expected_reduction / cost`; a candidate whose reduction
is unknown is not ranked as if it were large, and a candidate that cannot change
the decision is not asked at all.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional


@dataclass(frozen=True)
class Candidate:
    id: str
    uncertainty: float
    expected_reduction: float
    cost: float
    can_change_decision: bool = True

    def __post_init__(self) -> None:
        if not 0.0 <= float(self.uncertainty) <= 1.0:
            raise ValueError("uncertainty must be in [0, 1]")
        if not 0.0 <= float(self.expected_reduction) <= 1.0:
            raise ValueError("expected_reduction must be in [0, 1]")
        if self.cost < 0:
            raise ValueError("cost must be non-negative")


def value_of(candidate: Candidate) -> float:
    if not candidate.can_change_decision:
        return 0.0
    if candidate.cost <= 0:
        return round(candidate.uncertainty * candidate.expected_reduction, 6)
    return round(candidate.uncertainty * candidate.expected_reduction / candidate.cost, 6)


def choose(candidates: List[Candidate], *, max_cost: Optional[float] = None
           ) -> Dict[str, Any]:
    if max_cost is not None and max_cost < 0:
        raise ValueError("max_cost must be non-negative")
    ranked = sorted(((value_of(row), row) for row in candidates),
                    key=lambda pair: (-pair[0], pair[1].id))
    feasible = [row for _, row in ranked
                if row.can_change_decision
                and (max_cost is None or row.cost <= max_cost)]
    return {"chosen": feasible[0].id if feasible else None,
            "value": value_of(feasible[0]) if feasible else 0.0,
            "ranking": [{"id": row.id, "value": value_of(row)}
                        for _, row in ranked],
            "skipped": [row.id for row in candidates if not row.can_change_decision]}


def should_ask(question: Mapping[str, Any], *, threshold: float = 0.1) -> bool:
    candidate = Candidate(str(question.get("id", "?")),
                          float(question.get("uncertainty", 0.0)),
                          float(question.get("expected_reduction", 0.0)),
                          float(question.get("cost", 1.0)),
                          bool(question.get("can_change_decision", True)))
    return value_of(candidate) >= float(threshold)
