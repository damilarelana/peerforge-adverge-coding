"""Agent strategy registry (Part 31, Part 33).

Strategies are named, described, and selected by declared task signals. A
strategy with no matching signal is not selected, and the choice records which
signals fired so it can be disputed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Sequence


@dataclass(frozen=True)
class Strategy:
    name: str
    description: str
    signals: Sequence[str] = ()
    mode: str = "swarm_convergence"

    def __post_init__(self) -> None:
        if not self.name.strip() or not self.description.strip():
            raise ValueError("a strategy needs a name and a description")
        if not self.signals:
            raise ValueError("a strategy needs at least one signal")

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "description": self.description,
                "signals": list(self.signals), "mode": self.mode}


def select(signals: Iterable[str], strategies: List[Strategy], *,
           limit: int = 2) -> List[Dict[str, Any]]:
    present = {str(signal).lower() for signal in signals}
    scored = []
    for strategy in strategies:
        matched = sorted(present & {signal.lower() for signal in strategy.signals})
        if matched:
            scored.append((len(matched), strategy, matched))
    scored.sort(key=lambda row: (-row[0], row[1].name))
    return [{**row[1].as_dict(), "matched": row[2]}
            for row in scored[:max(1, int(limit))]]


def default_registry() -> List[Strategy]:
    return [
        Strategy("debug-first", "Reproduce, then narrow, then fix.",
                 ["bug", "failure", "regression"], "swarm_convergence"),
        Strategy("spec-first", "Read the contract before the code.",
                 ["spec", "contract", "invariant"], "swarm_reviewer"),
        Strategy("benchmark", "Measure before and after.",
                 ["benchmark", "performance", "latency"], "swarm_batch"),
        Strategy("security", "Threat-model before implementing.",
                 ["security", "auth", "permission"], "swarm_verifier"),
    ]
