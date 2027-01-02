"""Goodhart defense (Part 30).

A holdout set is evidence only if it stays out of the loop. The guard keeps a
partition of ids, refuses to serve holdout ids to a caller that asked for
training data, and reports how often an attempt was made. Releasing the holdout
requires an explicit, recorded reason.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Set

from adverge import timeutil


@dataclass
class Holdout:
    training: Set[str] = field(default_factory=set)
    holdout: Set[str] = field(default_factory=set)
    attempts: int = 0
    releases: List[Dict[str, str]] = field(default_factory=list)

    def partition(self, ids: Iterable[str], *, holdout_ratio: float = 0.2) -> Dict[str, Any]:
        rows = sorted({str(item) for item in ids})
        if not rows:
            raise ValueError("no ids to partition")
        if not 0.0 < holdout_ratio < 1.0:
            raise ValueError("holdout_ratio must be in (0, 1)")
        cut = max(1, int(round(len(rows) * float(holdout_ratio))))
        self.holdout = set(rows[-cut:])
        self.training = set(rows[:-cut])
        return {"training": len(self.training), "holdout": len(self.holdout),
                "holdout_ids": sorted(self.holdout)}

    def training_ids(self) -> List[str]:
        return sorted(self.training)

    def holdout_ids(self, *, reason: str = "") -> List[str]:
        if not reason.strip():
            self.attempts += 1
            raise PermissionError("holdout access requires a recorded reason")
        self.releases.append({"reason": reason, "ts": timeutil.iso()})
        return sorted(self.holdout)

    def leak_check(self, candidate_ids: Iterable[str]) -> Dict[str, Any]:
        leaked = sorted(set(map(str, candidate_ids)) & self.holdout)
        return {"leaked": leaked, "count": len(leaked), "ok": not leaked}

    def summary(self) -> Dict[str, Any]:
        return {"training": len(self.training), "holdout": len(self.holdout),
                "attempts": self.attempts, "releases": len(self.releases)}
