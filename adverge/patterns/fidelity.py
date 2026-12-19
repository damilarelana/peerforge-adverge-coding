"""Pattern fidelity (Part 49).

Checks that an instantiated pattern keeps its required fields. A missing field is
reported; a pattern that cannot be applied faithfully is not applied.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


def check(pattern: Dict[str, Any], *, required: Iterable[str]) -> Dict[str, Any]:
    fields = [str(field) for field in required]
    missing = [field for field in fields if field not in pattern
               or str(pattern.get(field, "")).strip() == ""]
    return {"pattern": pattern.get("id"), "missing": missing, "ok": not missing}
