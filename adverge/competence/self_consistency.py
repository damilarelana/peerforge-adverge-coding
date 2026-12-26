"""Self-consistency across samples (Part 239).

Majority agreement over N independent answers. A tie is not broken by luck: it
is reported as a tie with the tied options, and the caller decides. The
agreement rate is a measurement of the samples, not a confidence claim.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Hashable, Iterable, List, Optional, Tuple


@dataclass(frozen=True)
class Consensus:
    answer: Optional[Hashable]
    votes: int
    total: int
    agreement: float
    tied: bool
    counts: Dict[str, int]

    def as_dict(self) -> Dict[str, Any]:
        return {"answer": self.answer, "votes": self.votes,
                "total": self.total, "agreement": self.agreement,
                "tied": self.tied, "counts": dict(self.counts)}


def consensus(samples: Iterable[Hashable]) -> Consensus:
    rows = list(samples)
    if not rows:
        return Consensus(None, 0, 0, 0.0, False, {})
    counts: Dict[str, int] = {}
    original: Dict[str, Hashable] = {}
    for sample in rows:
        key = repr(sample)
        counts[key] = counts.get(key, 0) + 1
        original.setdefault(key, sample)
    ranked = sorted(counts.items(), key=lambda row: (-row[1], row[0]))
    top_key, top_votes = ranked[0]
    tied = len(ranked) > 1 and ranked[1][1] == top_votes
    answer = None if tied else original[top_key]
    return Consensus(answer, top_votes, len(rows),
                     round(top_votes / len(rows), 4), tied,
                     dict(sorted(counts.items())))


def agreed(samples: Iterable[Hashable], *, minimum: float = 0.8) -> Tuple[bool, Consensus]:
    result = consensus(samples)
    return (not result.tied and result.agreement >= minimum), result
