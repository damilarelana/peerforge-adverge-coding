"""Specification-fidelity check (Part 337).

A claim that cites Part 999 or INV-9999 is not a stronger claim; it is a broken
reference. This checker resolves cited stable IDs against the specification's
actual headings and invariant rows, and refuses unknown ones.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Iterable, Set

from adverge.decisions.primitives import DecisionKind, Verdict

PART_RE = re.compile(r"\bPart\s+([0-9]{1,3}[A-Z]?)\b")
INV_RE = re.compile(r"\bINV-([0-9]{3,4})\b")
TEST_RE = re.compile(r"\bT-[A-Z0-9]+(?:-[A-Z0-9]+)*-[0-9]+\b")
HEADING_RE = re.compile(r"^#\s*PART\s+([0-9]{1,3}[A-Z]?)\b", re.IGNORECASE | re.MULTILINE)


def spec_ids(spec_text: str) -> Dict[str, Set[str]]:
    parts = set(HEADING_RE.findall(spec_text))
    invers = set(INV_RE.findall(spec_text))
    return {"parts": parts, "invariants": invers}


def cited_ids(text: str) -> Dict[str, Set[str]]:
    return {"parts": set(PART_RE.findall(text)),
            "invariants": set(INV_RE.findall(text))}


def check(text: str, spec_text: str) -> Dict[str, object]:
    known = spec_ids(spec_text)
    cited = cited_ids(text)
    unknown_parts = sorted(cited["parts"] - known["parts"])
    unknown_invariants = sorted(cited["invariants"] - known["invariants"])
    return {"parts_cited": len(cited["parts"]),
            "invariants_cited": len(cited["invariants"]),
            "unknown_parts": unknown_parts,
            "unknown_invariants": unknown_invariants,
            "ok": not unknown_parts and not unknown_invariants}


def verdict(text: str, spec_path: Path | str,
            *, minimum_citations: int = 0) -> Verdict:
    try:
        spec_text = Path(spec_path).read_text(encoding="utf-8")
    except OSError:
        return Verdict(DecisionKind.ABSTAIN, 0.0, "spec unreadable")
    report = check(text, spec_text)
    citations = int(report["parts_cited"]) + int(report["invariants_cited"])
    if not report["ok"]:
        return Verdict(DecisionKind.DENY, 1.0,
                       "unknown ids: parts=%s invariants=%s"
                       % (report["unknown_parts"], report["unknown_invariants"]),
                       "MEASURED")
    if citations < minimum_citations:
        return Verdict(DecisionKind.ABSTAIN, 0.6,
                       "%d citation(s), %d required"
                       % (citations, minimum_citations), "MEASURED")
    return Verdict(DecisionKind.ALLOW, 1.0, "all cited ids resolve", "MEASURED")