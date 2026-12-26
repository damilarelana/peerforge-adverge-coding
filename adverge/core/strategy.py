"""Strategy selection (Part 33).

Selects a named strategy from declared task signals, with an explicit fallback
when nothing matches. The fallback is reported, so a default never looks like a
match.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping

DEFAULT_FALLBACK = "swarm_convergence"


def select(signals: Iterable[str], strategies: Mapping[str, Iterable[str]], *,
           fallback: str = DEFAULT_FALLBACK) -> Dict[str, Any]:
    present = {str(signal).lower() for signal in signals}
    scored: List[Dict[str, Any]] = []
    for name, tags in strategies.items():
        matched = sorted(present & {str(tag).lower() for tag in tags})
        if matched:
            scored.append({"strategy": name, "matched": matched})
    scored.sort(key=lambda row: (-len(row["matched"]), row["strategy"]))
    if scored:
        return {"chosen": scored[0]["strategy"], "fallback": False,
                "ranked": scored}
    return {"chosen": fallback, "fallback": True, "ranked": []}
