"""Hill-climbing acceptance (Part 35, Part 236).

Keeps the best known score and accepts a new candidate only when it improves by
more than the epsilon. A regression is recorded and rejected; the search never
silently keeps a worse state.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class HillClimb:
    epsilon: float = 0.01
    best_score: Optional[float] = None
    best: Any = None
    accepted: int = 0
    rejected: int = 0
    history: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.epsilon < 0:
            raise ValueError("epsilon must be non-negative")

    def offer(self, candidate: Any, score: float) -> Dict[str, Any]:
        score = float(score)
        if self.best_score is None or score > self.best_score + self.epsilon:
            self.best_score = score
            self.best = candidate
            self.accepted += 1
            verdict = "accepted"
        else:
            self.rejected += 1
            verdict = "rejected"
        row = {"verdict": verdict, "score": score, "best": self.best_score}
        self.history.append(row)
        return row

    def summary(self) -> Dict[str, Any]:
        return {"best_score": self.best_score, "accepted": self.accepted,
                "rejected": self.rejected, "epsilon": self.epsilon,
                "rounds": len(self.history)}
