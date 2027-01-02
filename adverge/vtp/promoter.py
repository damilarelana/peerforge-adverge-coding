"""VTP promotion (Part 325).

Promotes a protocol to the permanent suite only when it has evidence and no
failing expectation. A protocol without evidence stays provisional.
"""
from __future__ import annotations

from typing import Any, Dict, Mapping


def promote(protocol: Mapping[str, Any], *, failing: int = 0) -> Dict[str, Any]:
    evidence = list(protocol.get("evidence", []))
    if not evidence:
        return {"promoted": False, "reason": "no evidence", "state": "provisional"}
    if failing > 0:
        return {"promoted": False, "reason": "%d failing expectations" % failing,
                "state": "provisional"}
    return {"promoted": True, "reason": "", "state": "permanent"}
