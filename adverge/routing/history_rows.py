"""Routing history rows (Part 125).

Normalises recorded route changes into table rows for the settings surface. A row
missing a required field is dropped from the table and reported, so a malformed
history entry cannot render as a blank row.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List

REQUIRED = ("harness", "provider", "ts")


def to_rows(entries: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    rows = []
    invalid = []
    for entry in entries:
        missing = [field for field in REQUIRED if not str(entry.get(field, "")).strip()]
        if missing:
            invalid.append({"entry": dict(entry), "missing": missing})
            continue
        rows.append({"harness": str(entry["harness"]),
                     "provider": str(entry["provider"]),
                     "model": str(entry.get("model", "")),
                     "ts": str(entry["ts"]),
                     "reason": str(entry.get("reason", ""))})
    rows.sort(key=lambda row: (row["ts"], row["harness"]))
    return {"rows": rows, "invalid": invalid, "count": len(rows)}
