"""Full adversarial-convergence strategy (Part 9.2).

The full-AC loop is the reference strategy: every round generates, critiques,
revises, and verifies, and a round only counts when verification ran. This
module is the strategy descriptor the orchestrator consults for limits and
required artifacts; it does not run the loop itself.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class FullAC:
    rounds: int = 3
    min_critics: int = 2
    require_verification: bool = True
    tiebreak_round: int = 3

    def __post_init__(self) -> None:
        if self.rounds < 1:
            raise ValueError("rounds must be >= 1")
        if self.min_critics < 1:
            raise ValueError("min_critics must be >= 1")
        if not 1 <= self.tiebreak_round <= self.rounds:
            raise ValueError("tiebreak_round must be within the rounds")

    def plan(self) -> Dict[str, Any]:
        return {"mode": "swarm_convergence", "rounds": self.rounds,
                "min_critics": self.min_critics,
                "require_verification": self.require_verification,
                "tiebreak_round": self.tiebreak_round,
                "phases": ["generate", "critique", "revise", "verify"],
                "artifacts": ["draft", "critique", "verification"]}

    def validate_round(self, round_row: Dict[str, Any]) -> List[str]:
        problems = []
        if not round_row.get("drafts"):
            problems.append("no drafts")
        if len(round_row.get("critics", [])) < self.min_critics:
            problems.append("fewer than %d critics" % self.min_critics)
        if self.require_verification and not round_row.get("verification"):
            problems.append("verification did not run")
        return problems

    def as_dict(self) -> Dict[str, Any]:
        return {"rounds": self.rounds, "min_critics": self.min_critics,
                "require_verification": self.require_verification,
                "tiebreak_round": self.tiebreak_round}
