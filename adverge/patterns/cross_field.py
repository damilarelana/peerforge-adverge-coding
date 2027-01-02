"""Cross-field transfer (Part 49).

Transfers a pattern from one field to another only when the destination declares
the same interface. An incompatible destination is refused with the fields that
differ.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable


def transfer(pattern: Dict[str, Any], *, target_field: str,
             target_fields: Iterable[str]) -> Dict[str, Any]:
    required = [str(field) for field in pattern.get("requires", [])]
    available = {str(field) for field in target_fields}
    missing = [field for field in required if field not in available]
    return {"pattern": pattern.get("id"), "target_field": target_field,
            "missing": missing, "ok": not missing}
