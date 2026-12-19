"""Conformity detection (Part 31, Part 30).

Flags rounds where independent agents produced near-identical drafts: that is
evidence of collapse, not of agreement. The threshold is explicit and the
report names the cluster.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Sequence

from adverge.knowledge.reranker import tokenize

DEFAULT_THRESHOLD = 0.85


@dataclass(frozen=True)
class Cluster:
    members: List[str]
    similarity: float

    def as_dict(self) -> Dict[str, Any]:
        return {"members": list(self.members), "similarity": self.similarity}


def similarity(left: str, right: str) -> float:
    a, b = set(tokenize(left)), set(tokenize(right))
    if not a or not b:
        return 0.0
    return round(len(a & b) / len(a | b), 4)


def detect(drafts: Mapping[str, str], *,
           threshold: float = DEFAULT_THRESHOLD) -> Dict[str, Any]:
    if not 0.0 < threshold <= 1.0:
        raise ValueError("threshold must be in (0, 1]")
    names = sorted(drafts)
    edges = []
    for index, left in enumerate(names):
        for right in names[index + 1:]:
            score = similarity(drafts[left], drafts[right])
            if score >= threshold:
                edges.append((left, right, score))
    clusters: List[Cluster] = []
    seen = set()
    for left, right, score in edges:
        if left in seen and right in seen:
            continue
        members = sorted({left, right})
        clusters.append(Cluster(members, score))
        seen.update(members)
    return {"drafts": len(drafts), "threshold": threshold,
            "clusters": [cluster.as_dict() for cluster in clusters],
            "conformity": bool(clusters),
            "pairs": len(edges)}
