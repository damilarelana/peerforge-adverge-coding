"""Critique severity calibration (Part 130).

Reviewers over-call ``high``. This calibrator scores an objection from its
evidence (does it cite a failing test? an unsafe pattern? a missing docstring?)
and maps the score to severity with fixed thresholds. It can only move a
severity by one step per calibration, so a reviewer's judgement is adjusted,
not replaced.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Mapping

HIGH_MARKERS = ("does not parse", "syntax", "wrong behaviour", "no tests",
                "injection", "eval(", "exec(", "race", "unsafe")
MEDIUM_MARKERS = ("bare except", "missing return", "no behaviour", "tautolog",
                  "duplicate", "side effect", "unbounded")
LOW_MARKERS = ("docstring", "annotation", "naming", "readability", "comment")


def score(objection: Mapping[str, Any]) -> float:
    text = ("%s %s" % (objection.get("evidence", ""),
                       objection.get("suggestion", ""))).lower()
    value = 0.3
    if any(marker in text for marker in HIGH_MARKERS):
        value += 0.5
    if any(marker in text for marker in MEDIUM_MARKERS):
        value += 0.25
    if any(marker in text for marker in LOW_MARKERS):
        value -= 0.2
    if len(str(objection.get("evidence", ""))) >= 10:
        value += 0.1
    return round(min(1.0, max(0.0, value)), 3)


def severity_for(value: float) -> str:
    if value >= 0.75:
        return "high"
    if value >= 0.4:
        return "medium"
    return "low"


def calibrate(objections: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = [dict(objection) for objection in objections]
    changed: List[Dict[str, Any]] = []
    for row in rows:
        original = str(row.get("severity", "medium"))
        target = severity_for(score(row))
        # One step per calibration: no reviewer goes from low to high at once.
        order = ["low", "medium", "high"]
        if original not in order:
            original = "medium"
        delta = order.index(target) - order.index(original)
        delta = max(-1, min(1, delta))
        calibrated = order[order.index(original) + delta]
        row["calibrated_severity"] = calibrated
        row["calibration_score"] = score(row)
        if calibrated != original:
            row["original_severity"] = original
            changed.append(row)
    return {"objections": rows, "changed": len(changed),
            "changed_rows": changed,
            "counts": _counts(rows)}


def _counts(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {"high": 0, "medium": 0, "low": 0}
    for row in rows:
        counts[row.get("calibrated_severity", "medium")] += 1
    return counts