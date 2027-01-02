"""Sanity check applied to every draft regardless of mode (Part 9).

A draft is rejected before verification when it is empty, mostly repetition,
or (optionally) contains no code block. The check is deterministic and cheap;
it exists so that a broken generation never reaches the tool suite.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Mapping

DEFAULTS = {"min_length": 10, "max_repetition_ratio": 0.2,
            "require_code_blocks": False}


def _repetition_ratio(text: str) -> float:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return 1.0
    unique = len(set(lines))
    return 1.0 - (unique / len(lines))


def check(text: str, config: Mapping[str, Any] | None = None) -> Dict[str, Any]:
    """Return ``{ok, reasons}``; ``ok`` False means the draft is rejected."""
    heuristics = dict(DEFAULTS)
    if isinstance(config, Mapping):
        heuristics.update(config.get("heuristics", {}) or {})
    reasons = []
    body = (text or "").strip()
    if len(body) < int(heuristics["min_length"]):
        reasons.append("too_short")
    if _repetition_ratio(body) > float(heuristics["max_repetition_ratio"]):
        reasons.append("repetitive")
    if heuristics.get("require_code_blocks") and not re.search(r"```", body):
        reasons.append("no_code_block")
    return {"ok": not reasons, "reasons": reasons,
            "length": len(body), "repetition": round(_repetition_ratio(body), 3)}