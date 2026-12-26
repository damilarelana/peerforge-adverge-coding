"""Decision benchmarks (Part 34, Part 35).

Scores decisions against golden labels: accuracy and per-label confusion. A
decision with no golden label is `unlabelled` and excluded from accuracy rather
than counted as wrong.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Optional


def score(cases: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = []
    correct = 0
    labelled = 0
    confused: Dict[str, Dict[str, int]] = {}
    for case in cases:
        expected = case.get("expected")
        actual = case.get("actual")
        if expected is None:
            rows.append({"id": case.get("id"), "state": "unlabelled"})
            continue
        labelled += 1
        ok = str(expected) == str(actual)
        correct += 1 if ok else 0
        rows.append({"id": case.get("id"), "state": "correct" if ok else "wrong",
                     "expected": str(expected), "actual": str(actual)})
        bucket = confused.setdefault(str(expected), {})
        bucket[str(actual)] = bucket.get(str(actual), 0) + 1
    return {"cases": len(rows), "labelled": labelled, "correct": correct,
            "accuracy": round(correct / labelled, 4) if labelled else 0.0,
            "rows": rows, "confusion": {key: dict(sorted(value.items()))
                                        for key, value in sorted(confused.items())},
            "ok": labelled > 0 and correct == labelled}
