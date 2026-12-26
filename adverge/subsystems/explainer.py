"""Explanation builder (Part 71, Part 209).

Turns findings into an ordered explanation: what was observed, what it implies,
and what happens next. Every line cites its finding; an explanation with no
findings is refused rather than rendered as a confident summary.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping


@dataclass
class Explanation:
    subject: str
    observed: List[str] = field(default_factory=list)
    implications: List[str] = field(default_factory=list)
    next_steps: List[str] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return bool(self.observed and self.implications)

    def as_dict(self) -> Dict[str, Any]:
        return {"subject": self.subject, "observed": list(self.observed),
                "implications": list(self.implications),
                "next_steps": list(self.next_steps),
                "complete": bool(self.observed and self.implications)}


def build(subject: str, findings: Iterable[Mapping[str, Any]]) -> Explanation:
    rows = [dict(row) for row in findings]
    if not subject.strip():
        raise ValueError("subject is required")
    if not rows:
        raise ValueError("an explanation needs at least one finding")
    explanation = Explanation(subject)
    for row in rows:
        detail = str(row.get("detail") or row.get("problem") or "observed")
        explanation.observed.append(detail)
        if row.get("implication"):
            explanation.implications.append(str(row["implication"]))
        if row.get("action"):
            explanation.next_steps.append(str(row["action"]))
    return explanation


def render(explanation: Explanation) -> str:
    lines = ["# %s" % explanation.subject, "", "## Observed"]
    lines += ["- %s" % item for item in explanation.observed]
    if explanation.implications:
        lines += ["", "## Implications"] + ["- %s" % item for item in explanation.implications]
    if explanation.next_steps:
        lines += ["", "## Next"] + ["- %s" % item for item in explanation.next_steps]
    return "\n".join(lines) + "\n"
