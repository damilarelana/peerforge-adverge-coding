"""JIT guard (Part 215).

Decides whether a callable may be JIT-compiled: it must be deterministic and
declared. An undeclared callable is not compiled.
"""
from __future__ import annotations

from typing import Any, Dict


def eligible(function: Any, *, declared: bool) -> Dict[str, Any]:
    if not callable(function):
        return {"eligible": False, "reason": "not callable"}
    if not declared:
        return {"eligible": False, "reason": "not declared deterministic"}
    return {"eligible": True, "reason": ""}
