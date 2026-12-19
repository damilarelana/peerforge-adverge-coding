"""Decision splitting (Part 34).

Splits a decision into independent sub-questions and combines their verdicts the
same way as local_verdict: any reject rejects, any defer defers.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def split(question: Dict[str, Any], *, parts: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    rows = [dict(part) for part in parts]
    if not rows:
        return {"question": question.get("id"), "parts": [],
                "verdict": "defer", "reason": "no parts"}
    verdicts = [str(part.get("verdict", "defer")) for part in rows]
    if "reject" in verdicts:
        verdict = "reject"
    elif "defer" in verdicts:
        verdict = "defer"
    elif all(value == "accept" for value in verdicts):
        verdict = "accept"
    else:
        verdict = "defer"
    return {"question": question.get("id"), "parts": rows,
            "verdict": verdict, "counts": {value: verdicts.count(value)
                                           for value in sorted(set(verdicts))}}
