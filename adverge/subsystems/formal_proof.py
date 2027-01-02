"""Formal proof gating (Part 22, Part 3.7.2 PROP-3, Part 51).

A proof claim is accepted only when the claim file exists and lists steps with
discharged obligations. A missing claim file is `cannot_determine`; an empty
proof is not a proof.

Part 51: a checklist line saying ``done`` is not a proof either. When proof
artifacts are supplied (or discovered next to the claim), the verdict is
derived from the shared adapter verification in
``adverge.proof.proof_adapter.verify_artifacts``: no receipt → ``unverifiable``;
`sorry`/axiom/kernel blockers or a statement mismatch → ``failed``. A clean
token scan is not a correctness proof — the receipt is what makes a pass.

The legacy ``verdict`` field is retained for compatibility but is derived:
``verdict_derived`` is ``True`` and ``checklist_verdict`` reports the raw
checklist state. New callers should read ``proved`` and ``verification``.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from adverge.proof.proof_adapter import ARTIFACT_SUFFIXES, verify_artifacts


@dataclass(frozen=True)
class Obligation:
    id: str
    discharged: bool
    reason: str = ""


def load(path: Path | str) -> List[Obligation]:
    target = Path(path)
    if not target.is_file():
        raise FileNotFoundError(str(target))
    obligations: List[Obligation] = []
    for line in target.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^\s*[-*]\s*(?P<id>[A-Za-z0-9_.-]+)\s*:\s*(?P<state>done|open)\b",
                         line)
        if match:
            obligations.append(Obligation(match.group("id"),
                                          match.group("state") == "done"))
    return obligations


def check(claim_path: Path | str, *, artifacts: Optional[List[Any]] = None,
          theorem: Optional[str] = None,
          expected_statement: Optional[str] = None,
          receipt_file: Optional[str | Path] = None,
          disallowed_axioms: Optional[List[str]] = None) -> Dict[str, Any]:
    """Check a checklist claim and, when artifacts exist, the proof itself.

    ``artifacts`` may name the proof-language files produced for the claim; when
    omitted, proof-language files next to the claim file are verified. The
    returned ``verdict`` is the legacy compatibility field and is derived from
    ``proved``; ``checklist_verdict`` is the raw `done`/`open` checklist state.
    """
    target = Path(claim_path)
    if not target.is_file():
        return _cannot_determine("no claim file")
    obligations = load(target)
    if not obligations:
        return _cannot_determine("claim lists no obligations")
    open_rows = [row for row in obligations if not row.discharged]
    checklist_verdict = "proved" if not open_rows else "open"

    verification = None
    resolved_artifacts = artifacts
    if resolved_artifacts is None:
        try:
            discovered = sorted(
                path for path in target.parent.iterdir()
                if path.is_file()
                and path.suffix.lower() in ARTIFACT_SUFFIXES)
        except OSError:
            discovered = []
        if discovered:
            resolved_artifacts = discovered
    if resolved_artifacts:
        verification = verify_artifacts(
            list(resolved_artifacts), theorem=theorem,
            expected_statement=expected_statement,
            receipt_file=receipt_file,
            disallowed_axioms=disallowed_axioms)

    if verification is None:
        # Nothing to verify: a `done` checklist alone is not a proof. `verdict`
        # is preserved for compatibility with the legacy checklist contract.
        proved = False
        verdict = checklist_verdict
        reasons = (["undischarged obligations"] if open_rows
                   else ["checklist passed but no proof artifact was verified"])
    else:
        proved = checklist_verdict == "proved" \
            and verification["state"] == "proved"
        verdict = _derived_verdict(checklist_verdict, verification["state"])
        if proved:
            reasons = []
        elif open_rows:
            reasons = ["undischarged obligations"] + list(
                verification["reasons"])
        else:
            reasons = list(verification["reasons"]) or [
                "adapter verification state %s" % verification["state"]]
    reason = "" if proved else (reasons[0] if reasons else "not proved")
    return {
        "verdict": verdict,
        # Compatibility field: `verdict` is derived, never a raw checklist pass.
        "verdict_derived": True,
        "verdict_source": ("checklist+adapter-verification"
                           if verification is not None else "checklist-only"),
        "checklist_verdict": checklist_verdict,
        "proved": proved,
        "proved_derived_from": "adapter-verification",
        "reason": reason,
        "reasons": reasons,
        "receipt_required": True,
        "obligations": [{"id": row.id, "discharged": row.discharged,
                         "reason": row.reason} for row in obligations],
        "open": [row.id for row in open_rows],
        "verification": verification,
    }


def _derived_verdict(checklist_verdict: str, state: str) -> str:
    if checklist_verdict == "open":
        return "open"
    if state == "proved":
        return "proved"
    if state == "failed":
        return "open"
    return "cannot_determine"


def _cannot_determine(reason: str) -> Dict[str, Any]:
    return {
        "verdict": "cannot_determine",
        "verdict_derived": True,
        "verdict_source": "checklist-only",
        "checklist_verdict": "cannot_determine",
        "proved": False,
        "proved_derived_from": "adapter-verification",
        "reason": reason,
        "reasons": [reason],
        "receipt_required": True,
        "obligations": [],
        "open": [],
        "verification": None,
    }
