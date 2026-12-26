"""Critique diversity meter (Part 130, Part 337).

Five reviewers saying the same thing is one review. This meter measures lens
spread, evidence uniqueness, and severity spread, and reports a score in [0, 1]
so a low-diversity critique phase can be flagged instead of trusted.
"""
from __future__ import annotations

import hashlib
import math
import re
from typing import Any, Dict, Iterable, List, Mapping

LENS_WEIGHT = 0.4
UNIQUENESS_WEIGHT = 0.4
SEVERITY_WEIGHT = 0.2


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())[:300]


def _entropy(counts: Iterable[int]) -> float:
    values = [count for count in counts if count > 0]
    total = sum(values)
    if total <= 1 or len(values) <= 1:
        return 0.0
    entropy = -sum((count / total) * math.log2(count / total) for count in values)
    return entropy / math.log2(len(values))


def measure(objections: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = [dict(objection) for objection in objections]
    if not rows:
        return {"count": 0, "diversity": 0.0, "lens_entropy": 0.0,
                "unique_evidence": 0.0, "duplicates": 0, "ok": False}
    lens_counts: Dict[str, int] = {}
    severity_counts: Dict[str, int] = {}
    seen: Dict[str, int] = {}
    duplicates = 0
    for row in rows:
        lens = str(row.get("lens", "correctness"))
        lens_counts[lens] = lens_counts.get(lens, 0) + 1
        severity = str(row.get("severity", "medium"))
        severity_counts[severity] = severity_counts.get(severity, 0) + 1
        key = hashlib.sha256(_normalise(str(row.get("evidence", ""))).encode()).hexdigest()
        if key in seen:
            duplicates += 1
        seen[key] = seen.get(key, 0) + 1

    lens_entropy = round(_entropy(lens_counts.values()), 3)
    unique_ratio = round(len(seen) / len(rows), 3)
    severity_spread = round(len(severity_counts) / 3.0, 3)
    diversity = round(lens_entropy * LENS_WEIGHT
                      + unique_ratio * UNIQUENESS_WEIGHT
                      + severity_spread * SEVERITY_WEIGHT, 3)
    return {
        "count": len(rows),
        "diversity": diversity,
        "lens_entropy": lens_entropy,
        "lens_counts": dict(sorted(lens_counts.items())),
        "unique_evidence": unique_ratio,
        "duplicates": duplicates,
        "severity_counts": dict(sorted(severity_counts.items())),
        "ok": diversity >= 0.5,
    }


def flag_low_diversity(report: Mapping[str, Any], *, minimum: float = 0.5) -> List[str]:
    reasons = []
    if float(report.get("diversity", 0.0)) < minimum:
        reasons.append("diversity %.3f < %.2f" % (report.get("diversity", 0.0), minimum))
    if int(report.get("duplicates", 0)) > 0:
        reasons.append("%d duplicate evidence line(s)" % report["duplicates"])
    if float(report.get("lens_entropy", 0.0)) == 0.0 and int(report.get("count", 0)) > 1:
        reasons.append("all objections share one lens")
    return reasons