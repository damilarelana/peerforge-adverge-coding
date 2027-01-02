"""Route circuit checks (Part 33, Part 125).

Refuses a route whose circuit is open, with the circuit name. A closed or
half-open circuit is allowed; half-open is allowed exactly once.
"""
from __future__ import annotations

from typing import Any, Dict


def check(route: str, circuit: str, *, state: str,
          half_open_probe: bool = False) -> Dict[str, Any]:
    if state == "open":
        return {"allowed": False, "reason": "circuit open for %s" % circuit}
    if state == "half-open" and half_open_probe:
        return {"allowed": True, "reason": "half-open probe"}
    if state == "half-open":
        return {"allowed": False, "reason": "half-open is probing"}
    if state != "closed":
        return {"allowed": False, "reason": "unknown circuit state: %s" % state}
    return {"allowed": True, "reason": "circuit closed", "route": route}
