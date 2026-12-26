"""WavefunctionBench-style eval rigor (Part 361).

Per-slice recall with binomial standard error, a completeness rule that refuses
to call an empty report "0%", and a hard target-metric gate that prevents "we
measured something, so we are done". Rows without a `system_slice` fail to load.
Rows without known-answer identifiers are excluded from the denominator and
reported as skipped.

Stdlib only. No placeholders.
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional


def _known_identifiers(row: Dict) -> List[str]:
    """Return the row's known-answer identifiers, deduplicated, in order.

    A non-list value is a malformed eval row, not an empty one: silently
    treating it as empty would move a real row into `skipped` and inflate the
    measured recall.
    """
    raw = row.get("known_answer_identifiers")
    if raw is None:
        return []
    if not isinstance(raw, (list, tuple)):
        raise ValueError(
            "known_answer_identifiers must be a list in row %r"
            % (row.get("id"),))
    seen = set()
    out: List[str] = []
    for value in raw:
        text = str(value)
        if text not in seen:
            seen.add(text)
            out.append(text)
    return out


def _min_recall(row: Dict) -> float:
    """Return the row threshold; a non-numeric value is a named error."""
    raw = row.get("min_recall", 0.5)
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError("min_recall must be numeric in row %r" % (row.get("id"),))
    value = float(raw)
    if not 0.0 <= value <= 1.0:
        raise ValueError("min_recall must be within 0..1 in row %r"
                         % (row.get("id"),))
    return value


def load_eval_set(path: Path | str) -> List[Dict]:
    """Load JSONL eval rows in file order; each row must carry `system_slice`."""
    rows: List[Dict] = []
    target = Path(path)
    for number, line in enumerate(target.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError as exc:
            raise ValueError("invalid JSON at %s:%d: %s" % (target, number, exc)) from exc
        if not isinstance(row, dict):
            raise ValueError("eval row at %s:%d is not an object" % (target, number))
        if not row.get("system_slice"):
            raise ValueError("missing system_slice in row %r" % (row.get("id"),))
        # Validate the row now so a malformed set fails at load, not halfway
        # through a measurement that then reports a partial denominator.
        _known_identifiers(row)
        _min_recall(row)
        rows.append(row)
    return rows


def recall_by_slice(
    eval_rows: List[Dict],
    retrieved_ids: List[str],
    min_n_for_ci: int = 10,
) -> Dict[str, Dict]:
    """Aggregate recall per `system_slice`.

    `n` counts rows with a non-empty `known_answer_identifiers`; `skipped`
    counts rows without one. Binomial SE is emitted only when
    `n >= min_n_for_ci` and `0 < p < 1`. `retrieved_ids` is deduplicated, and so
    are identifiers inside one row, so a repeated identifier cannot inflate a
    row's match fraction.
    """
    per_slice: Dict[str, List[Dict]] = defaultdict(list)
    for row in eval_rows:
        if not row.get("system_slice"):
            raise ValueError("row missing system_slice: %r" % (row.get("id"),))
        per_slice[str(row["system_slice"])].append(row)

    seen = {str(value) for value in retrieved_ids}
    out: Dict[str, Dict] = {}
    for name, rows in per_slice.items():
        n = 0
        hits = 0
        skipped = 0
        for row in rows:
            known = _known_identifiers(row)
            if not known:
                skipped += 1
                continue
            n += 1
            matched = sum(1 for identifier in known if identifier in seen)
            if matched / len(known) >= _min_recall(row):
                hits += 1
        p: Optional[float] = (hits / n) if n else None
        if p is None:
            se = None
            point_only = True
        elif n >= int(min_n_for_ci) and 0.0 < p < 1.0:
            se = math.sqrt(p * (1.0 - p) / n)
            point_only = False
        else:
            se = None
            point_only = True
        out[name] = {
            "n": n,
            "hits": hits,
            "skipped": skipped,
            "recall": p,
            "recall_se": se,
            "recall_with_ci": ("%.3f ± %.3f" % (p, se)) if se is not None else None,
            "point_only": point_only,
        }
    return out


def build_report(
    eval_rows: List[Dict],
    retrieved_ids: List[str],
    min_n_for_ci: int = 10,
) -> Dict:
    """Return the complete report shape: `per_slice` plus completeness facts.

    A report whose usable-row count is zero is `incomplete`, not "0% recall".
    The distinction matters: `0.0` reads as a measured failure, while an empty
    eval set is no measurement at all.
    """
    per_slice = recall_by_slice(eval_rows, retrieved_ids, min_n_for_ci)
    usable = sum(int(row.get("n") or 0) for row in per_slice.values())
    return {
        "per_slice": per_slice,
        "usable_rows": usable,
        "skipped_rows": sum(int(row.get("skipped") or 0)
                            for row in per_slice.values()),
        "min_n_for_ci": int(min_n_for_ci),
        "incomplete": usable == 0,
        "slices": sorted(per_slice),
    }


def report_complete(report: Optional[Dict]) -> bool:
    """A report is complete only when it carries `per_slice` and usable rows."""
    if not isinstance(report, dict) or "per_slice" not in report:
        return False
    if report.get("incomplete"):
        return False
    per_slice = report.get("per_slice") or {}
    return bool(per_slice) and any(int(row.get("n") or 0) > 0
                                   for row in per_slice.values())


def target_met(session: Dict, target_metric: Optional[Dict]) -> Optional[bool]:
    """Return True/False when configured, else None.

    Missing name/value while enabled is a configuration error, not a silent
    fallback. Comparison is absolute distance against tolerance.
    """
    if not target_metric or not target_metric.get("enabled", False):
        return None
    name = target_metric.get("name")
    value = target_metric.get("value")
    if not name or value is None:
        raise ValueError("target_metric enabled but name/value missing")
    tolerance = float(target_metric.get("tolerance", 0.0))
    for sub_question in session.get("sub_questions", []):
        for round_row in sub_question.get("rounds", []):
            for record in round_row.get("records", []):
                if name in record:
                    try:
                        if abs(float(record[name]) - float(value)) <= tolerance:
                            return True
                    except (TypeError, ValueError):
                        continue
    return False


def continue_after_saturation(session: Dict,
                              target_metric: Optional[Dict]) -> bool:
    """True when a saturated session must keep going.

    Saturation is not completion. When a target is configured and unmet the run
    continues; when no target is configured there is nothing to satisfy, so
    saturation ends the run.
    """
    met = target_met(session, target_metric)
    return met is False


__all__ = ["load_eval_set", "recall_by_slice", "build_report",
           "report_complete", "target_met", "continue_after_saturation"]
