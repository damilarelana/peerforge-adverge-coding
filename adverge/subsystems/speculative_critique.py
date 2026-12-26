"""Pre-registered critique (Part 26, Part 30).

Critiques are attached to change kinds before the change is made, so the review
criterion exists before the author knows the result. A change kind with no
registered critique is reported, not silently unchecked.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Set


@dataclass(frozen=True)
class Critique:
    id: str
    kinds: tuple
    question: str
    severity: str = "medium"

    def __post_init__(self) -> None:
        if not self.id.strip() or not self.question.strip():
            raise ValueError("a critique needs an id and a question")
        if not self.kinds:
            raise ValueError("a critique needs at least one change kind")
        if self.severity not in ("low", "medium", "high"):
            raise ValueError("unknown severity: %s" % self.severity)

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "kinds": list(self.kinds),
                "question": self.question, "severity": self.severity}


DEFAULT_CATALOG = (
    Critique("C-DEAD", ("control", "button"), "Does this control reach a route?"),
    Critique("C-404", ("route", "api"), "Does the path exist on the server?"),
    Critique("C-TEST", ("fix", "bug"), "Did the test fail before the change?"),
    Critique("C-EMPTY", ("store", "query"), "Is a failed read reported as empty?"),
    Critique("C-SECRET", ("log", "config"), "Can a secret reach this output?"),
    Critique("C-MIGRATION", ("migration", "schema"), "Is there a rollback path?"),
)


def applicable(kinds: Iterable[str],
               catalog: Iterable[Critique] = DEFAULT_CATALOG) -> Dict[str, Any]:
    present: Set[str] = {str(kind).lower() for kind in kinds}
    rows = [critique for critique in catalog
            if present & {kind.lower() for kind in critique.kinds}]
    rows.sort(key=lambda critique: (critique.severity != "high", critique.id))
    covered = {kind for critique in rows for kind in critique.kinds if kind.lower() in present}
    return {"kinds": sorted(present), "critiques": [row.as_dict() for row in rows],
            "unchecked": sorted(present - covered)}


def require(kinds: Iterable[str], catalog: Iterable[Critique] = DEFAULT_CATALOG) -> List[Dict[str, Any]]:
    report = applicable(kinds, catalog)
    if report["unchecked"]:
        raise ValueError("no registered critique for: %s" % report["unchecked"])
    return report["critiques"]
