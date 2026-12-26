"""Swarm convergence report (Part 133).

Reports whether agents agree: the share of agents sharing the majority answer and
whether that share clears the threshold. A tie is reported as a tie.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def report(answers: Mapping[str, str], *, threshold: float = 0.8) -> Dict[str, Any]:
    if not 0.0 < threshold <= 1.0:
        raise ValueError("threshold must be in (0, 1]")
    if not answers:
        return {"agents": 0, "converged": False, "reason": "no answers"}
    counts: Dict[str, int] = {}
    for value in answers.values():
        counts[value] = counts.get(value, 0) + 1
    ranked = sorted(counts.items(), key=lambda row: (-row[1], row[0]))
    share = round(ranked[0][1] / len(answers), 4)
    tied = len(ranked) > 1 and ranked[1][1] == ranked[0][1]
    return {"agents": len(answers), "majority": ranked[0][0], "share": share,
            "converged": share >= threshold and not tied, "tied": tied,
            "counts": dict(sorted(counts.items()))}
