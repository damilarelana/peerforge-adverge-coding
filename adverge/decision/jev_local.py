"""Local JEV decisions (Part 34).

Chooses an action by expected value with a defer band: a value inside the band
defers rather than forcing a choice.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def decide(options: Iterable[Mapping[str, Any]], *, threshold: float = 0.0) -> Dict[str, Any]:
    rows = [dict(row) for row in options]
    if not rows:
        return {"verdict": "defer", "reason": "no options"}
    scored = [{"id": row.get("id"), "value": float(row.get("value", 0.0))}
              for row in rows]
    scored.sort(key=lambda row: (-row["value"], str(row["id"])))
    best = scored[0]
    if best["value"] < threshold:
        return {"verdict": "defer", "reason": "best value below threshold",
                "best": best}
    return {"verdict": "accept", "choice": best["id"], "value": best["value"],
            "ranking": scored}
