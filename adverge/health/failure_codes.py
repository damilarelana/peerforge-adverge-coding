"""Failure codes (Part 33).

A closed set of failure codes with their retryability. An unknown code is
`unknown` and never retried silently.
"""
from __future__ import annotations

from typing import Any, Dict

CODES = {
    "E_TIMEOUT": True,
    "E_RATE_LIMIT": True,
    "E_NETWORK": True,
    "E_PARSE": False,
    "E_ASSERTION": False,
    "E_PERMISSION": False,
}


def describe(code: str) -> Dict[str, Any]:
    if code in CODES:
        return {"code": code, "known": True, "retryable": CODES[code]}
    return {"code": code, "known": False, "retryable": False,
            "reason": "unknown code"}
