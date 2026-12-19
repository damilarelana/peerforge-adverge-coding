"""Clean-room verification (Part 32, Part 38).

Verifies a submission against the acceptance criteria only: the verifier never
receives the reference implementation, so it cannot reward resemblance. A
criterion with no observed evidence is `not-shown`, which is not a pass.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List


@dataclass(frozen=True)
class Criterion:
    id: str
    statement: str

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.statement.strip():
            raise ValueError("a criterion needs an id and a statement")


@dataclass
class Observation:
    criterion: str
    outcome: str
    evidence: str = ""

    def __post_init__(self) -> None:
        if self.outcome not in ("pass", "fail", "not-shown"):
            raise ValueError("unknown outcome: %s" % self.outcome)


def verify(criteria: List[Criterion],
           observations: Iterable[Observation]) -> Dict[str, Any]:
    seen = {observation.criterion: observation for observation in observations}
    rows: List[Dict[str, Any]] = []
    for criterion in criteria:
        observed = seen.get(criterion.id)
        if observed is None:
            rows.append({"id": criterion.id, "state": "not-shown",
                         "evidence": "", "statement": criterion.statement})
            continue
        rows.append({"id": criterion.id, "state": observed.outcome,
                     "evidence": observed.evidence,
                     "statement": criterion.statement})
    failed = [row for row in rows if row["state"] != "pass"]
    return {"criteria": len(rows), "results": rows,
            "ok": bool(rows) and not failed, "failed": failed,
            "not_shown": [row["id"] for row in rows if row["state"] == "not-shown"]}
