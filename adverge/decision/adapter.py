"""Decision adapter (Part 34).

Normalises a backend's answer into a Verdict-shaped dict. An unknown verdict
from a backend is `defer`, never coerced to accept.
"""
from __future__ import annotations

from typing import Any, Dict


def normalise(answer: Dict[str, Any]) -> Dict[str, Any]:
    verdict = str(answer.get("verdict", "")).lower()
    if verdict not in ("accept", "reject", "defer"):
        verdict = "defer"
    return {"verdict": verdict, "reason": str(answer.get("reason", "")),
            "rule": answer.get("rule"), "evidence": list(answer.get("evidence", []))}
