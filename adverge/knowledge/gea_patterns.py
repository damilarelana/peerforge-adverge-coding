"""Group-experience patterns (Part 49).

Turns recorded group-experience entries into named patterns with support counts
and a recommendation. A pattern seen once is reported as `provisional`; only a
repeated pattern is `supported`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping


@dataclass(frozen=True)
class Pattern:
    id: str
    successes: int
    attempts: int
    support: float
    state: str

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "successes": self.successes,
                "attempts": self.attempts, "support": self.support,
                "state": self.state}


def build(entries: Iterable[Mapping[str, Any]], *,
          supported_at: int = 3) -> List[Pattern]:
    counts: Dict[str, Dict[str, int]] = {}
    for entry in entries:
        ident = str(entry.get("id", "")).strip()
        if not ident:
            continue
        row = counts.setdefault(ident, {"successes": 0, "attempts": 0})
        row["attempts"] += 1
        if entry.get("success"):
            row["successes"] += 1
    out = []
    for ident, row in sorted(counts.items()):
        support = round(row["successes"] / row["attempts"], 4) if row["attempts"] else 0.0
        state = ("supported" if row["attempts"] >= supported_at
                 else "provisional")
        out.append(Pattern(ident, row["successes"], row["attempts"], support, state))
    return out


def recommend(patterns: Iterable[Pattern], *, minimum_support: float = 0.6
              ) -> List[Dict[str, Any]]:
    return [pattern.as_dict() for pattern in patterns
            if pattern.state == "supported" and pattern.support >= minimum_support]
