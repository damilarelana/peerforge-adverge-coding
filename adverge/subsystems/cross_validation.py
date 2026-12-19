"""Cross-validation of verifier verdicts (Part 31, Part 32).

Two verifiers agreeing is evidence; disagreeing is a conflict that must be
reported, not averaged. A missing verdict is `unknown`, and `unknown` never
counts as agreement.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

PASS, FAIL, UNKNOWN = "pass", "fail", "unknown"


def normalise(verdict: Any) -> str:
    text = str(verdict or "").strip().lower()
    if text in ("pass", "passed", "ok", "green", "true"):
        return PASS
    if text in ("fail", "failed", "red", "false", "error"):
        return FAIL
    return UNKNOWN


def combine(verdicts: Iterable[Any]) -> Dict[str, Any]:
    rows = [normalise(verdict) for verdict in verdicts]
    if not rows:
        return {"verdict": UNKNOWN, "agreement": False, "reason": "no verdicts"}
    unique = sorted(set(rows))
    if len(unique) == 1:
        return {"verdict": rows[0], "agreement": True, "count": len(rows),
                "reason": "all %d verifiers agree" % len(rows)}
    if UNKNOWN in unique:
        return {"verdict": UNKNOWN, "agreement": False, "count": len(rows),
                "reason": "a verifier returned no verdict", "verdicts": rows}
    return {"verdict": FAIL, "agreement": False, "count": len(rows),
            "conflict": True, "verdicts": rows,
            "reason": "verifiers disagree; a conflict is a failure"}


def require_agreement(verdicts: Iterable[Any]) -> str:
    report = combine(verdicts)
    if not report["agreement"]:
        raise ValueError(report["reason"])
    return report["verdict"]
