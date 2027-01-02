"""Fork runner (Part 325).

Runs a branch worker and normalises its outcome. An exception is a failed branch
with the error text, never a crash into the parent.
"""
from __future__ import annotations

from typing import Any, Callable, Dict


def run(worker: Callable[[], Any]) -> Dict[str, Any]:
    if not callable(worker):
        raise ValueError("worker must be callable")
    try:
        return {"ok": True, "value": worker(), "error": ""}
    except Exception as exc:
        return {"ok": False, "value": None,
                "error": "%s: %s" % (type(exc).__name__, exc)}
