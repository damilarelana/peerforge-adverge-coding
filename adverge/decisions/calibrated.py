"""Confidence calibration (Part 234, Part 270).

A raw score is not a probability. This module fits a small, monotone,
deterministic calibration (equal-width bins with Laplace smoothing and
shrinkage toward the base rate) and exposes the expected calibration error so
the fit can be judged instead of trusted.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, List, Mapping, Sequence, Tuple

DEFAULT_BINS = 10
PRIOR_WEIGHT = 4.0


@dataclass
class Calibrator:
    bins: int = DEFAULT_BINS
    base_rate: float = 0.5
    counts: List[float] = field(default_factory=list)
    positives: List[float] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.bins < 2:
            raise ValueError("bins must be >= 2")
        if not self.counts:
            self.counts = [0.0] * self.bins
            self.positives = [0.0] * self.bins
        if len(self.counts) != self.bins or len(self.positives) != self.bins:
            raise ValueError("counts/positives must match bins")

    # ------------------------------------------------------------- fitting
    def fit(self, samples: Iterable[Tuple[float, int]]) -> "Calibrator":
        rows = [(float(score), int(label)) for score, label in samples]
        if not rows:
            raise ValueError("cannot fit a calibrator without samples")
        for score, label in rows:
            if not 0.0 <= score <= 1.0:
                raise ValueError("score out of range: %r" % score)
            if label not in (0, 1):
                raise ValueError("label must be 0 or 1")
            index = min(self.bins - 1, int(score * self.bins))
            self.counts[index] += 1
            self.positives[index] += label
        self.base_rate = round(sum(label for _, label in rows) / len(rows), 6)
        return self

    # ------------------------------------------------------------ predict
    def predict(self, score: float) -> float:
        score = min(1.0, max(0.0, float(score)))
        index = min(self.bins - 1, int(score * self.bins))
        count = self.counts[index]
        positives = self.positives[index]
        # Shrink each bin toward the base rate so a sparse bin cannot claim 0/1.
        value = (positives + PRIOR_WEIGHT * self.base_rate) / (count + PRIOR_WEIGHT)
        return round(min(1.0, max(0.0, value)), 6)

    def expected_calibration_error(self, samples: Iterable[Tuple[float, int]]) -> float:
        rows = list(samples)
        if not rows:
            raise ValueError("cannot measure ECE without samples")
        total = len(rows)
        error = 0.0
        for index in range(self.bins):
            bucket = [label for score, label in rows
                      if min(self.bins - 1, int(float(score) * self.bins)) == index]
            if not bucket:
                continue
            mean_score = sum(float(score) for score, _ in rows
                             if min(self.bins - 1, int(float(score) * self.bins)) == index) / len(bucket)
            accuracy = sum(bucket) / len(bucket)
            error += abs(accuracy - mean_score) * len(bucket) / total
        return round(error, 6)

    def as_dict(self) -> dict:
        return {"bins": self.bins, "base_rate": self.base_rate,
                "counts": list(self.counts), "positives": list(self.positives)}

    @classmethod
    def from_dict(cls, payload: Mapping) -> "Calibrator":
        return cls(bins=int(payload.get("bins", DEFAULT_BINS)),
                   base_rate=float(payload.get("base_rate", 0.5)),
                   counts=list(payload.get("counts", [])),
                   positives=list(payload.get("positives", [])))