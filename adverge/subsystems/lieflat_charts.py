"""Lie-flat chart data (Part 216).

Turns a named series into a chart model a renderer can draw: values, domain,
and a plain-text fallback. Chart data is validated before it is drawn, so a
renderer never receives ragged series or NaN.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Sequence


@dataclass(frozen=True)
class Series:
    name: str
    values: Sequence[float]
    unit: str = ""

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("series name is required")
        if not self.values:
            raise ValueError("series %r has no values" % self.name)
        for value in self.values:
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise ValueError("series %r has a non-numeric value" % self.name)
            if math.isnan(float(value)) or math.isinf(float(value)):
                raise ValueError("series %r has a non-finite value" % self.name)


def build(series: Series, *, labels: Sequence[str] | None = None) -> Dict[str, Any]:
    values = [float(value) for value in series.values]
    if labels is not None and len(labels) != len(values):
        raise ValueError("labels and values must have the same length")
    return {"name": series.name, "unit": series.unit, "values": values,
            "labels": list(labels) if labels else [str(index) for index in range(len(values))],
            "min": min(values), "max": max(values),
            "total": round(sum(values), 6),
            "mean": round(sum(values) / len(values), 6)}


def as_text(chart: Dict[str, Any], *, width: int = 40) -> str:
    values = chart["values"]
    peak = max(1e-9, chart["max"])
    lines = ["%s%s" % (chart["name"], (" (%s)" % chart["unit"]) if chart["unit"] else "")]
    for label, value in zip(chart["labels"], values):
        bar = "#" * max(0, int(round((value / peak) * width)))
        lines.append("%-10s %s %s" % (label, bar, value))
    return "\n".join(lines)
