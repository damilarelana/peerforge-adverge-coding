"""Pushback classifier (Part 130, Part 239).

Not every claim deserves the same resistance. A confident absolute claim with no
evidence gets hard pushback; a hedged claim with partial evidence gets a
question; a claim with measured evidence passes. The classifier is deterministic
and explains itself.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

ABSOLUTE = ("always", "never", "proven", "guaranteed", "impossible", "all cases",
            "100%", "definitely", "certain")
EVIDENCE_MARKERS = ("test", "measured", "ledger", "reproduced", "benchmark",
                    "exit 0", "coverage")


def classify(claim: str, *, evidence: Optional[str] = None,
             confidence: float = 0.5) -> Dict[str, Any]:
    text = (claim or "").strip()
    if not text:
        raise ValueError("claim is required")
    lowered = text.lower()
    evidence_text = (evidence or "").lower()
    has_evidence = any(marker in evidence_text for marker in EVIDENCE_MARKERS)
    absolute = any(marker in lowered for marker in ABSOLUTE)

    if has_evidence and confidence >= 0.6:
        level, reason = "none", "claim is supported by named evidence"
    elif has_evidence or confidence >= 0.6:
        level, reason = "soft", "evidence or confidence is partial"
    elif absolute:
        level, reason = "hard", "absolute claim with no named evidence"
    else:
        level, reason = "soft", "no evidence offered"
    questions = _questions(text, has_evidence, absolute, level)
    return {"level": level, "reason": reason, "questions": questions,
            "confidence": round(float(confidence), 3),
            "evidence": bool(has_evidence)}


def _questions(claim: str, has_evidence: bool, absolute: bool,
               level: str) -> List[str]:
    if level == "none":
        return []
    questions: List[str] = []
    if not has_evidence:
        questions.append("Which command produced this result, and what did it print?")
    if absolute:
        questions.append("What counterexample would make this claim false?")
    if len(claim) > 400:
        questions.append("Can the claim be stated in one sentence?")
    questions.append("Which file or ledger entry records the evidence?")
    return questions[:4]


def escalate(current: str, proposed: str) -> str:
    order = {"none": 0, "soft": 1, "hard": 2}
    if proposed not in order or current not in order:
        raise ValueError("unknown pushback level")
    return proposed if order[proposed] > order[current] else current