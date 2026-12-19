"""Init manifest (Part 281).

Builds a manifest of imported modules with their source hashes. A missing module
path is recorded as unavailable; it is not omitted silently.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable

from adverge.security.canonical import sha256_hex


def build(root: Path | str, modules: Iterable[str]) -> Dict[str, Any]:
    base = Path(root)
    rows: Dict[str, Any] = {}
    for name in modules:
        target = base / name
        rows[name] = ({"sha256": sha256_hex(target.read_bytes())}
                      if target.is_file() else {"unavailable": True})
    return {"modules": rows, "count": len(rows),
            "unavailable": sorted(name for name, row in rows.items()
                                  if row.get("unavailable"))}
