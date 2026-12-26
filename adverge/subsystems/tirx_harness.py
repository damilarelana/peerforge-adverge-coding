"""Repetition-detector harness (Part 251).

Runs the TIRX detector over labelled fixtures and reports detected/expected
counts, so a threshold change is measured against known cases instead of tuned
by feel.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Sequence

from adverge.subsystems.tirx_detector import detect


@dataclass(frozen=True)
class Fixture:
    name: str
    calls: Sequence[Mapping[str, Any]]
    expected: bool

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("fixture name is required")


def evaluate(fixtures: Iterable[Fixture], *, threshold: int = 3) -> Dict[str, Any]:
    rows: List[Dict[str, Any]] = []
    true_positive = false_positive = true_negative = false_negative = 0
    for fixture in fixtures:
        report = detect(fixture.calls, threshold=threshold)
        detected = bool(report["repeated"])
        if detected and fixture.expected:
            true_positive += 1
        elif detected and not fixture.expected:
            false_positive += 1
        elif not detected and fixture.expected:
            false_negative += 1
        else:
            true_negative += 1
        rows.append({"fixture": fixture.name, "expected": fixture.expected,
                     "detected": detected,
                     "repeats": len(report["repeats"])})
    return {"fixtures": len(rows), "threshold": threshold, "rows": rows,
            "true_positive": true_positive, "false_positive": false_positive,
            "true_negative": true_negative, "false_negative": false_negative,
            "ok": false_positive == 0 and false_negative == 0}
