"""Prefetch planning (Part 122).

Chooses the next blocks from an access trace using a first-order transition
model: the most likely successor of the last access, then the most frequent
overall. Guesses are listed in order; a guess with no evidence is not invented.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any, Dict, Iterable, List


def plan(trace: Iterable[str], *, ahead: int = 3) -> Dict[str, Any]:
    if ahead < 1:
        raise ValueError("ahead must be >= 1")
    rows = list(trace)
    if not rows:
        return {"last": None, "prefetch": [], "observed": False}
    transitions: Dict[str, Counter] = defaultdict(Counter)
    for previous, current in zip(rows, rows[1:]):
        transitions[previous][current] += 1
    frequency = Counter(rows)
    last = rows[-1]
    chosen: List[str] = []
    for candidate, _ in transitions.get(last, Counter()).most_common():
        if candidate not in chosen:
            chosen.append(candidate)
    for candidate, _ in frequency.most_common():
        if len(chosen) >= ahead:
            break
        if candidate not in chosen and candidate != last:
            chosen.append(candidate)
    return {"last": last, "prefetch": chosen[:ahead],
            "observed": bool(chosen), "model": "first-order transitions"}
