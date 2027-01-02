"""Tier-3 live evaluation (Part 45).

Runs a live evaluation only when the environment declares it. Otherwise the
result is `skipped`, not a fabricated pass.
"""
from __future__ import annotations

from typing import Any, Dict


def gate(*, enabled: bool, live: bool) -> Dict[str, Any]:
    if not enabled:
        return {"run": False, "state": "skipped", "reason": "tier-3 disabled"}
    if not live:
        return {"run": False, "state": "skipped", "reason": "not a live environment"}
    return {"run": True, "state": "running"}
