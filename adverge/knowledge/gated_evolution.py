"""Gated evolution (Part 43).

Promotes a change only when the gate passes and the sample count clears the
floor. A gate failure is reported with its reason, not overridden.
"""
from __future__ import annotations

from typing import Any, Dict


def evaluate(*, gate: Dict[str, Any], sample: int, minimum: int = 3) -> Dict[str, Any]:
    if not gate.get("ok"):
        return {"promote": False, "reason": "gate failed: %s" % gate.get("reason", "")}
    if sample < minimum:
        return {"promote": False, "reason": "sample below minimum",
                "sample": sample}
    return {"promote": True, "reason": "", "sample": sample}
