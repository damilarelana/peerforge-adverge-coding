"""Mode integration metadata (Part 9).

Describes which subsystems a mode uses, so a mode cannot silently omit a required
phase. A mode with no critique phase is reported when AC is expected.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping

REQUIRED_FOR_AC = {"critique", "revise", "verify"}


def validate(mode: str, phases: Iterable[str]) -> Dict[str, Any]:
    present = {str(phase).lower() for phase in phases}
    if mode in ("swarm_solo", "swarm_relay"):
        return {"mode": mode, "ok": True, "missing": [], "adversarial": False}
    missing = sorted(REQUIRED_FOR_AC - present)
    return {"mode": mode, "ok": not missing, "missing": missing,
            "adversarial": True}
