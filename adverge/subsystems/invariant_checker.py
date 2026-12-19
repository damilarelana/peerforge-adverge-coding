"""Invariant evaluation (Part 22, Part 26).

Runs declared predicates over an artifact and reports each result. A predicate
that raises is `error`, which is not a pass; an invariant with no predicate is
refused rather than being treated as satisfied.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Mapping, Optional

STATES = ("pass", "fail", "error", "skipped")


@dataclass
class Invariant:
    id: str
    statement: str
    predicate: Callable[[Any], bool]
    severity: str = "high"

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("invariant id is required")
        if not callable(self.predicate):
            raise ValueError("predicate must be callable")
        if self.severity not in ("low", "medium", "high"):
            raise ValueError("unknown severity: %s" % self.severity)


def check(invariants: List[Invariant], artifact: Any) -> Dict[str, Any]:
    results: List[Dict[str, Any]] = []
    for invariant in invariants:
        try:
            passed = bool(invariant.predicate(artifact))
            state = "pass" if passed else "fail"
            detail = ""
        except Exception as exc:
            state = "error"
            detail = "%s: %s" % (type(exc).__name__, exc)
        results.append({"id": invariant.id, "state": state,
                        "severity": invariant.severity, "detail": detail})
    failures = [row for row in results if row["state"] != "pass"]
    return {"total": len(results), "results": results,
            "failed": failures, "ok": not failures,
            "high_failed": [row["id"] for row in failures
                            if row["severity"] == "high"]}


def require(invariants: List[Invariant], artifact: Any) -> None:
    report = check(invariants, artifact)
    if not report["ok"]:
        raise ValueError("invariants failed: %s"
                         % ", ".join(row["id"] for row in report["failed"]))
