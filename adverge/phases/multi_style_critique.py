"""Multi-style critique (Part 10, Part 26).

Runs several named critique lenses over one draft. A lens that finds nothing
says so; the result never claims a lens ran when its checklist was empty. Each
finding names the lens and the line it came from.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping

LENSES = {
    "correctness": ("off by one", "wrong", "returns none", "mutable default"),
    "security": ("eval(", "shell=true", "pickle.loads", "verify=false"),
    "performance": ("o(n^2)", "sleep(", "in a loop", "n+1"),
    "clarity": ("todo", "fixme", "xxx", "hack"),
}


@dataclass
class Objection:
    lens: str
    line: int
    problem: str
    severity: str = "medium"
    evidence: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return {"lens": self.lens, "line": self.line, "problem": self.problem,
                "severity": self.severity, "evidence": self.evidence}


def critique(draft: str, *, lenses: Iterable[str] = tuple(LENSES)) -> Dict[str, Any]:
    text = draft or ""
    objections: List[Objection] = []
    per_lens: Dict[str, int] = {}
    for lens in lenses:
        markers = LENSES.get(lens)
        if markers is None:
            raise ValueError("unknown lens: %s" % lens)
        count = 0
        for number, line in enumerate(text.splitlines(), start=1):
            lowered = line.lower()
            for marker in markers:
                if marker in lowered:
                    objections.append(Objection(lens, number, marker,
                                                "high" if lens == "security" else "medium",
                                                line.strip()[:160]))
                    count += 1
        per_lens[lens] = count
    return {"lenses": per_lens, "objections": [row.as_dict() for row in objections],
            "count": len(objections), "clean": not objections}
