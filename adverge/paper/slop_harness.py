"""Slop harness (Part 129).

Runs the slop measure over labelled examples and reports false negatives: text
marked clean that contains a listed marker.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping

from adverge.paper.slop_measures import measure


def evaluate(examples: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = []
    false_negatives = []
    for example in examples:
        report = measure(str(example.get("text", "")))
        expected_clean = bool(example.get("clean", True))
        if expected_clean and not report["clean"]:
            false_negatives.append(str(example.get("id", "?")))
        rows.append({"id": example.get("id"), "clean": report["clean"],
                     "score": report["score"]})
    return {"examples": len(rows), "false_negatives": false_negatives,
            "ok": not false_negatives, "rows": rows}
