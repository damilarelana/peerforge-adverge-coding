"""PCIe audit (Part 139).

Checks declared PCIe links for degraded generation or width. A link below the
expected generation is reported degraded, with the numbers.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


def audit(devices: Iterable[Mapping[str, Any]], *, expected_gen: int = 4,
          expected_width: int = 16) -> Dict[str, Any]:
    rows = []
    for device in devices:
        gen = int(device.get("gen", 0))
        width = int(device.get("width", 0))
        degraded = gen < expected_gen or width < expected_width
        rows.append({"device": device.get("name"), "gen": gen, "width": width,
                     "degraded": degraded})
    return {"devices": len(rows), "degraded": [row["device"] for row in rows
                                               if row["degraded"]],
            "rows": rows, "ok": not any(row["degraded"] for row in rows)}
