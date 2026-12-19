"""Physics-discovery harness (Part 139).

Records a physical-systems probe (units, parameters) and returns a normalized
record. A parameter without a unit is refused: an unlabelled number is not data.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def probe(system: str, parameters: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    if not str(system).strip():
        raise ValueError("system is required")
    rows = []
    for parameter in parameters:
        if not str(parameter.get("unit", "")).strip():
            raise ValueError("parameter %r has no unit" % parameter.get("name"))
        rows.append({"name": str(parameter.get("name", "")),
                     "value": parameter.get("value"),
                     "unit": str(parameter["unit"])})
    return {"system": system, "parameters": rows, "count": len(rows)}
