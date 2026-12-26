"""Metric layers and palette mapping (Part 346).

A metric becomes a visual layer through declared thresholds, not a gradient
invented per view. Every value gets a label from the ordered bands; a value
outside the bands is clamped and said so.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional

PALETTE = {
    "good": "#7FD99A",
    "warn": "#FFB74D",
    "bad": "#FF6E6E",
    "neutral": "#8A8AA0",
}

DEFAULT_BANDS = ((0.8, "good"), (0.5, "warn"), (0.0, "bad"))


@dataclass(frozen=True)
class Layer:
    name: str
    metric: str
    bands: tuple = DEFAULT_BANDS
    unit: str = ""
    normalize: Optional[Callable[[float], float]] = None

    def __post_init__(self) -> None:
        if not self.name or not self.metric:
            raise ValueError("layer name and metric are required")
        if not self.bands:
            raise ValueError("layer %s has no bands" % self.name)

    def classify(self, value: float) -> Dict[str, Any]:
        raw = float(value)
        # Metrics have different ranges; ``normalize`` maps them to [0, 1]
        # before the bands are applied. Without it, values are ratios already.
        clamped = (max(0.0, min(1.0, float(self.normalize(raw))))
                   if self.normalize else max(0.0, min(1.0, raw)))
        label = "bad"
        for threshold, name in sorted(self.bands, reverse=True):
            if clamped >= float(threshold):
                label = name
                break
        return {"layer": self.name, "metric": self.metric,
                "value": round(clamped, 4), "raw": round(raw, 4), "label": label,
                "colour": PALETTE.get(label, PALETTE["neutral"]),
                "unit": self.unit}


def classify_many(layers: Iterable[Layer],
                  metrics: Mapping[str, float]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    missing: List[str] = []
    for layer in layers:
        if layer.metric not in metrics:
            missing.append(layer.metric)
            continue
        out[layer.name] = layer.classify(metrics[layer.metric])
    return {"layers": out, "missing": sorted(missing),
            "ok": bool(out) and not missing}


def coverage_layer() -> Layer:
    return Layer("coverage", "coverage_line", unit="ratio")


def complexity_layer() -> Layer:
    return Layer("complexity", "cyclomatic_complexity",
                 bands=((0.6, "bad"), (0.35, "warn"), (0.0, "good")),
                 normalize=lambda value: min(1.0, value / 20.0))


def budget_layer() -> Layer:
    return Layer("budget", "budget_ratio",
                 bands=((0.9, "bad"), (0.7, "warn"), (0.0, "good")))