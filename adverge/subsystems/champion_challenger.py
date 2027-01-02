"""Champion/challenger comparison (Part 32, Part 35).

The challenger replaces the champion only when it wins by a declared margin on
the same sample. A tie, a regression, or too few samples keeps the champion —
a change without evidence is not an improvement.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence


@dataclass
class Decision:
    promote: bool
    champion_score: float
    challenger_score: float
    margin: float
    reason: str

    def as_dict(self) -> Dict[str, Any]:
        return {"promote": self.promote,
                "champion_score": round(self.champion_score, 6),
                "challenger_score": round(self.challenger_score, 6),
                "margin": round(self.margin, 6), "reason": self.reason}


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def decide(champion: Sequence[float], challenger: Sequence[float], *,
           margin: float = 0.05, min_samples: int = 3,
           allow_regression: bool = False) -> Decision:
    if len(champion) < min_samples or len(challenger) < min_samples:
        return Decision(False, 0.0, 0.0, 0.0,
                        "need at least %d samples" % min_samples)
    ch = _mean([float(v) for v in champion])
    cl = _mean([float(v) for v in challenger])
    delta = cl - ch
    if delta < 0 and not allow_regression:
        return Decision(False, ch, cl, delta, "challenger regressed")
    if delta < margin:
        return Decision(False, ch, cl, delta,
                        "challenger did not clear the %.2f margin" % margin)
    return Decision(True, ch, cl, delta, "challenger won by %.3f" % delta)
