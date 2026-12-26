"""Config refinement (Part 137).

Applies overrides only for keys that already exist, so a typo does not silently
introduce a new setting. Unknown keys are reported.
"""
from __future__ import annotations

from typing import Any, Dict, Mapping


def refine(config: Mapping[str, Any], overrides: Mapping[str, Any]) -> Dict[str, Any]:
    merged = dict(config)
    unknown = sorted(key for key in overrides if key not in config)
    for key, value in overrides.items():
        if key in merged:
            merged[key] = value
    return {"config": merged, "unknown": unknown, "applied": len(overrides) - len(unknown)}
