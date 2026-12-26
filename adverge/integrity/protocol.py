"""Inter-agent protocol validation (Part 26, Part 31).

Validates a message envelope before it is routed: required fields, a known kind,
and a payload shape. A malformed message is refused; it is not delivered with
missing fields filled in silently.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping

KINDS = ("request", "response", "critique", "verification", "event", "error")
REQUIRED = ("kind", "from", "to", "id")


def validate(message: Mapping[str, Any]) -> Dict[str, Any]:
    problems: List[Dict[str, str]] = []
    for field in REQUIRED:
        if not str(message.get(field, "")).strip():
            problems.append({"field": field, "problem": "is required"})
    kind = str(message.get("kind", ""))
    if kind and kind not in KINDS:
        problems.append({"field": "kind", "problem": "unknown kind %r" % kind})
    if kind in ("request", "response") and "payload" not in message:
        problems.append({"field": "payload", "problem": "is required for %s" % kind})
    if kind == "error" and not str(message.get("detail", "")).strip():
        problems.append({"field": "detail", "problem": "is required for error"})
    return {"ok": not problems, "problems": problems, "kind": kind}


def require(message: Mapping[str, Any]) -> Dict[str, Any]:
    report = validate(message)
    if not report["ok"]:
        raise ValueError("invalid message: %s" % report["problems"])
    return dict(message)
