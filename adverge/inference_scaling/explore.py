"""Scaling exploration (Part 215).

Chooses the cheapest engine that meets a requirement. No engine meeting the
requirement returns `None` with the shortfall, never the closest guess.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def choose(engines: Iterable[Dict[str, Any]], *, context_tokens: int,
           max_cost: float) -> Dict[str, Any]:
    if max_cost < 0:
        raise ValueError("max_cost must be non-negative")
    eligible = [engine for engine in engines
                if int(engine.get("context_window", 0)) >= context_tokens
                and float(engine.get("cost", 0.0)) <= max_cost]
    if not eligible:
        return {"chosen": None, "reason": "no engine meets the requirement"}
    eligible.sort(key=lambda engine: (float(engine.get("cost", 0.0)),
                                      str(engine.get("id"))))
    return {"chosen": eligible[0]["id"], "cost": eligible[0].get("cost"),
            "candidates": len(eligible)}
