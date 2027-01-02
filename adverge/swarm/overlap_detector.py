"""Overlap detection (Part 133).

Finds agents doing near-identical work by comparing their outputs. Overlap above
the threshold is reported as duplicated effort.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping

from adverge.knowledge.reranker import tokenize


def similarity(left: str, right: str) -> float:
    a, b = set(tokenize(left)), set(tokenize(right))
    if not a or not b:
        return 0.0
    return round(len(a & b) / len(a | b), 4)


def detect(outputs: Mapping[str, str], *, threshold: float = 0.8) -> Dict[str, Any]:
    if not 0.0 < threshold <= 1.0:
        raise ValueError("threshold must be in (0, 1]")
    names = sorted(outputs)
    pairs = []
    for index, left in enumerate(names):
        for right in names[index + 1:]:
            score = similarity(outputs[left], outputs[right])
            if score >= threshold:
                pairs.append({"left": left, "right": right, "similarity": score})
    return {"agents": len(names), "pairs": pairs, "overlap": bool(pairs)}
