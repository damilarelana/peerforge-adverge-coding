"""Confidence card (Part 209).

A card states what is measured, what is derived, and what is unknown, with the
counts behind each line. It never renders a confidence number for an
unmeasured claim; the card says `unknown` instead.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional

PROVENANCE = ("MEASURED", "DERIVED", "UNKNOWN")


@dataclass
class Line:
    label: str
    value: Any
    provenance: str
    note: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {"label": self.label, "value": self.value,
                "provenance": self.provenance, "note": self.note}


@dataclass
class Card:
    subject: str
    lines: List[Line] = field(default_factory=list)

    def add(self, label: str, value: Any, *, provenance: str = "MEASURED",
            note: str = "") -> None:
        if provenance not in PROVENANCE:
            raise ValueError("unknown provenance: %s" % provenance)
        self.lines.append(Line(label, value, provenance, note))

    def as_dict(self) -> Dict[str, Any]:
        unknown = [line.label for line in self.lines if line.provenance == "UNKNOWN"]
        return {"subject": self.subject,
                "lines": [line.as_dict() for line in self.lines],
                "unknown": unknown,
                "complete": bool(self.lines) and not unknown}


def build(subject: str, evidence: Mapping[str, Any]) -> Dict[str, Any]:
    card = Card(subject)
    for key in sorted(evidence):
        value = evidence[key]
        if value is None:
            card.add(key.replace("_", " "), "unknown", provenance="UNKNOWN",
                     note="no measurement recorded")
        elif isinstance(value, dict) and "value" in value:
            card.add(key.replace("_", " "), value["value"],
                     provenance=str(value.get("provenance", "DERIVED")),
                     note=str(value.get("note", "")))
        else:
            card.add(key.replace("_", " "), value, provenance="MEASURED")
    return card.as_dict()
