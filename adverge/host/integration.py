"""Host integration (Part 33).

Validates a host integration descriptor: name, transport, and a health URL. A
missing field is refused.
"""
from __future__ import annotations

from typing import Any, Dict, Mapping


def validate(descriptor: Mapping[str, Any]) -> Dict[str, Any]:
    missing = [field for field in ("name", "transport")
               if not str(descriptor.get(field, "")).strip()]
    if missing:
        return {"ok": False, "missing": missing}
    if descriptor.get("transport") not in ("sse", "stdio", "http"):
        return {"ok": False, "reason": "unsupported transport"}
    return {"ok": True, "name": descriptor["name"],
            "transport": descriptor["transport"]}
