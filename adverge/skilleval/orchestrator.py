"""Skill evaluation orchestrator (Part 64).

Three tiers, in order: structure, deduplication, live evidence. Tier 3 is a
reporting tier — when no live evaluator exists, it reports UNAVAILABLE and the
skill is not promoted. A synthetic score is refused, never averaged in.
"""
from __future__ import annotations

from typing import Any, Callable, Dict, Iterable, Mapping, Optional

from adverge.skilleval.tier1_validate import validate as tier1
from adverge.skilleval.tier2_dedup import dedupe as tier2

LiveEvaluator = Callable[[Mapping[str, Any]], Mapping[str, Any]]


def evaluate(record: Mapping[str, Any], existing: Iterable[Mapping[str, Any]] = (),
             *, live: Optional[LiveEvaluator] = None,
             min_live_score: float = 0.6) -> Dict[str, Any]:
    result: Dict[str, Any] = {"name": record.get("name", ""),
                              "tiers": {}, "promotable": False}
    one = tier1(dict(record))
    result["tiers"]["tier1"] = one
    if not one["ok"]:
        result["status"] = "rejected"
        return result
    two = tier2(record, existing)
    result["tiers"]["tier2"] = two
    if not two["ok"]:
        result["status"] = "rejected" if two["decision"] == "reject" else "duplicate"
        return result
    if live is None:
        result["tiers"]["tier3"] = {"tier": 3, "status": "UNAVAILABLE",
                                    "provenance": "NONE",
                                    "note": "no live evaluator; gate not passed"}
        result["status"] = "declared"
        return result
    try:
        outcome = dict(live(record) or {})
    except Exception as exc:
        result["tiers"]["tier3"] = {"tier": 3, "status": "ERROR",
                                    "error": "%s: %s" % (type(exc).__name__, exc)}
        result["status"] = "failed"
        return result
    provenance = str(outcome.get("provenance", "MEASURED")).upper()
    score = outcome.get("score")
    if provenance == "SYNTHETIC" or not isinstance(score, (int, float)):
        result["tiers"]["tier3"] = {"tier": 3, "status": "UNAVAILABLE",
                                    "provenance": provenance,
                                    "note": "synthetic or missing score refused"}
        result["status"] = "declared"
        return result
    passed = float(score) >= float(min_live_score)
    result["tiers"]["tier3"] = {"tier": 3, "status": "PASS" if passed else "FAIL",
                                "score": round(float(score), 4),
                                "provenance": provenance}
    result["status"] = "promotable" if passed else "failed"
    result["promotable"] = passed
    return result