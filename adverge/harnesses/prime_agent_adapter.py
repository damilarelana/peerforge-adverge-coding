"""Prime-agent adapter (Part 138).

Maps a prime-agent payload to a tool call and keeps its provenance. An action
without an id is refused.
"""
from __future__ import annotations

from typing import Any, Dict, Mapping


def adapt(payload: Mapping[str, Any]) -> Dict[str, Any]:
    ident = str(payload.get("id") or "").strip()
    action = str(payload.get("action") or "").strip()
    if not ident or not action:
        raise ValueError("id and action are required")
    return {"id": ident, "tool": action,
            "args": dict(payload.get("arguments", {})),
            "harness": "prime-agent"}
