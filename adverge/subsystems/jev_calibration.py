"""Calibration metrics (Part 30, Part 202).

Expected Calibration Error from confidence/outcome pairs: bin by confidence,
compare mean confidence to observed accuracy, and weight by bin population. A
system that is always confident and often wrong shows a large ECE; the module
reports the number and the per-bin rows behind it.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Sequence

DEFAULT_BINS = 10


@dataclass(frozen=True)
class Prediction:
    confidence: float
    correct: bool

    def __post_init__(self) -> None:
        if not 0.0 <= float(self.confidence) <= 1.0:
            raise ValueError("confidence must be in [0, 1]")


def bin_of(confidence: float, bins: int) -> int:
    if bins < 1:
        raise ValueError("bins must be >= 1")
    index = int(float(confidence) * bins)
    return min(bins - 1, max(0, index))


def calibration(predictions: Sequence[Prediction], *,
                bins: int = DEFAULT_BINS) -> Dict[str, Any]:
    if not predictions:
        return {"n": 0, "ece": None, "bins": [], "ok": False}
    buckets: Dict[int, List[Prediction]] = {}
    for prediction in predictions:
        buckets.setdefault(bin_of(prediction.confidence, bins), []).append(prediction)
    rows: List[Dict[str, Any]] = []
    ece = 0.0
    for index in range(bins):
        bucket = buckets.get(index, [])
        if not bucket:
            continue
        mean_conf = sum(item.confidence for item in bucket) / len(bucket)
        accuracy = sum(1 for item in bucket if item.correct) / len(bucket)
        weight = len(bucket) / len(predictions)
        gap = abs(mean_conf - accuracy)
        ece += gap * weight
        rows.append({"bin": index, "count": len(bucket),
                     "confidence": round(mean_conf, 4),
                     "accuracy": round(accuracy, 4),
                     "gap": round(gap, 4)})
    ece = round(ece, 4)
    return {"n": len(predictions), "ece": ece, "bins": rows,
            "overconfident": round(sum(row["confidence"] - row["accuracy"]
                                       for row in rows), 4),
            "ok": ece <= 0.1}
