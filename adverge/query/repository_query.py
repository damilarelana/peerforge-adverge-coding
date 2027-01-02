"""Repository queries (Part 227).

Answers a path query against a repository snapshot, refusing escapes. A missing
path is `None`, not a fabricated match.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable


def find(root: Path | str, *, suffix: str = ".py", contains: str = "") -> Dict[str, Any]:
    base = Path(root).resolve()
    rows = []
    for path in base.rglob("*" + suffix):
        if not path.is_file() or base not in path.resolve().parents:
            continue
        if contains and contains not in path.read_text(encoding="utf-8",
                                                       errors="ignore"):
            continue
        rows.append(str(path.relative_to(base)))
    return {"matches": sorted(rows), "count": len(rows)}
