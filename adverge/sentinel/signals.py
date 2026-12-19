"""Sentinel signal type (Parts 165, 325).

A sentinel signal is a bounded observation: a score in [0, 1], the detector
that produced it, and a human-readable detail. Severity is derived from the
score by one shared mapping so two detectors cannot disagree about "critical".
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List

from adverge import timeutil

SEVERITIES = ("info", "warning", "critical")


@dataclass(frozen=True)
class Signal:
    kind: str
    score: float
    detail: str = ""
    source: str = ""
    ts: str = ""

    def __post_init__(self) -> None:
        if not self.kind:
            raise ValueError("signal kind is required")
        if not 0.0 <= float(self.score) <= 1.0:
            raise ValueError("signal score must be in [0, 1]")
        object.__setattr__(self, "score", float(self.score))
        object.__setattr__(self, "ts", self.ts or timeutil.iso())

    @property
    def severity(self) -> str:
        return severity_for(self.score)

    def as_dict(self) -> Dict[str, Any]:
        return {"kind": self.kind, "score": self.score, "severity": self.severity,
                "detail": self.detail, "source": self.source, "ts": self.ts}


def severity_for(score: float, *, warning: float = 0.4,
                 critical: float = 0.75) -> str:
    if score >= critical:
        return "critical"
    if score >= warning:
        return "warning"
    return "info"


def worst(signals: Iterable[Dict[str, Any]]) -> str:
    order = {name: index for index, name in enumerate(SEVERITIES)}
    return max((str(row.get("severity", "info")) for row in signals),
               key=lambda name: order.get(name, 0), default="info")


def normalise(signals: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows = []
    for signal in signals:
        payload = dict(signal)
        if payload.get("severity") not in SEVERITIES:
            payload["severity"] = severity_for(float(payload.get("score", 0.0)))
        rows.append(payload)
    return rows