"""Backend adapter (Part 34).

Coerces a backend response into accept/reject/defer. An unrecognised verdict
defers; a response with no reason is refused.
"""
from __future__ import annotations

from typing import Any, Dict


def adapt(answer: Dict[str, Any]) -> Dict[str, Any]:
    verdict = str(answer.get("verdict", "")).lower()
    if verdict not in ("accept", "reject", "defer"):
        verdict = "defer"
    reason = str(answer.get("reason", "")).strip()
    return {"verdict": verdict, "reason": reason or "no reason given",
            "valid": bool(reason)}
