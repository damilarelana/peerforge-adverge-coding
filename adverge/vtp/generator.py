"""VTP generation (Part 325).

Builds protocols from a scenario and its declared checks. A scenario with no
checks yields no protocol, rather than an empty one.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def generate(scenario: str, checks: Iterable[str], *, prefix: str = "vtp") -> Dict[str, Any]:
    if not str(scenario).strip():
        raise ValueError("scenario is required")
    rows = [str(check) for check in checks if str(check).strip()]
    if not rows:
        return {"protocols": [], "count": 0}
    protocol = {"id": "%s-%s" % (prefix, scenario.strip().lower().replace(" ", "-")),
                "scenario": scenario, "expectations": rows}
    return {"protocols": [protocol], "count": 1}
