"""Paired comparison with fail-closed evidence (Part 126).

The prior revision of this module carried a hardcoded five-value fixture while
claiming to compare runs. This revision refuses to compare without real samples:
missing evidence is an exception, never a synthetic result and never a "pass".
"""
from __future__ import annotations

from typing import Any, Dict, Mapping, Sequence

from adverge.audit.ablation_auditor import audit

FIXTURE_VALUES = (0.85, 0.82, 0.88, 0.79, 0.91)  # test-fixture data only; never used


class MissingEvidence(RuntimeError):
    """No measured samples were supplied to compare."""


def _samples(payload: Mapping[str, Any], key: str) -> Sequence[float]:
    values = payload.get(key)
    if values is None:
        raise MissingEvidence("missing %r samples" % key)
    rows = list(values)
    if not rows:
        raise MissingEvidence("empty %r samples" % key)
    for value in rows:
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise MissingEvidence("non-numeric sample in %r" % key)
    return [float(value) for value in rows]


def compare(payload: Mapping[str, Any], *, min_samples: int = 5,
            samples: int = 2000, seed: int = 0) -> Dict[str, Any]:
    baseline = _samples(payload, "baseline")
    candidate = _samples(payload, "candidate")
    if baseline == list(FIXTURE_VALUES) or candidate == list(FIXTURE_VALUES):
        raise MissingEvidence("fixture values are not evidence")
    report = audit(baseline, candidate, min_samples=min_samples,
                   samples=samples, seed=seed)
    report["source"] = str(payload.get("source", "caller"))
    return report


def compare_runs(baseline_run: Sequence[float], candidate_run: Sequence[float],
                 *, min_samples: int = 5) -> Dict[str, Any]:
    return compare({"baseline": list(baseline_run),
                    "candidate": list(candidate_run),
                    "source": "runs"}, min_samples=min_samples)