"""Routing signals (Part 333).

A signal is a typed observation with a severity. Severity is derived from the
policy's thresholds, not asserted by the producer: the producer reports a value,
the policy decides how alarming it is.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List

from adverge import timeutil

SEVERITIES = ("info", "warning", "critical")


@dataclass(frozen=True)
class Signal:
    kind: str
    value: float
    source: str = ""
    ts: str = ""
    detail: str = ""

    def __post_init__(self) -> None:
        if not self.kind:
            raise ValueError("signal kind is required")
        object.__setattr__(self, "ts", self.ts or timeutil.iso())
        object.__setattr__(self, "value", float(self.value))

    def as_dict(self) -> Dict[str, Any]:
        return {"kind": self.kind, "value": self.value, "source": self.source,
                "ts": self.ts, "detail": self.detail}


def severity_for(value: float, *, warning: float, critical: float) -> str:
    if value >= critical:
        return "critical"
    if value >= warning:
        return "warning"
    return "info"


def from_metric(kind: str, value: float, *, warning: float, critical: float,
                source: str = "", detail: str = "") -> Dict[str, Any]:
    signal = Signal(kind, value, source=source, detail=detail)
    payload = signal.as_dict()
    payload["severity"] = severity_for(signal.value, warning=warning,
                                       critical=critical)
    return payload


def worst(signals: Iterable[Dict[str, Any]]) -> str:
    order = {name: index for index, name in enumerate(SEVERITIES)}
    return max((str(row.get("severity", "info")) for row in signals),
               key=lambda name: order.get(name, 0), default="info")


def collect(rows: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Normalise a mixed batch; unknown severities become info, never critical."""
    out = []
    for row in rows:
        payload = dict(row)
        if payload.get("severity") not in SEVERITIES:
            payload["severity"] = "info"
        out.append(payload)
    return out