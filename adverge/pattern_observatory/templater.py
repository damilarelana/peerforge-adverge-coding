"""Pattern templating (Part 227).

Renders an observatory report from a template with required slots. A missing slot
is an error; the template never renders with a blank placeholder.
"""
from __future__ import annotations

from typing import Any, Dict, Mapping

TEMPLATE = ("# Pattern observatory\n\nobserved: {observed}\ndominant: {dominant}\n"
            "share: {share}\n")


def render(values: Mapping[str, Any]) -> Dict[str, Any]:
    required = ["observed", "dominant", "share"]
    missing = [key for key in required if key not in values]
    if missing:
        return {"ok": False, "missing": missing, "text": ""}
    return {"ok": True, "missing": [], "text": TEMPLATE.format(**values)}
