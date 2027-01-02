"""TIRX utilities (Part 251).

Small deterministic helpers: stable hashing of call arguments and a bounded
preview string. A preview never claims to be the full payload.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping


def digest(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def preview(value: Any, *, limit: int = 120) -> str:
    if limit < 1:
        raise ValueError("limit must be >= 1")
    text = value if isinstance(value, str) else json.dumps(value, sort_keys=True,
                                                           default=str)
    if len(text) <= limit:
        return text
    return text[:limit] + "...(%d chars)" % len(text)


def args_key(call: Mapping[str, Any]) -> str:
    return digest({"tool": call.get("tool"), "args": call.get("args", {})})
