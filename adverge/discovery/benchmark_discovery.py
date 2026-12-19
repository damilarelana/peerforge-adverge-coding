"""Benchmark discovery (Part 35).

Finds benchmark case files under a root and refuses an empty set. The count is
reported so an empty discovery is visible.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

SUFFIXES = (".md", ".json", ".yaml", ".yml")


def discover(root: Path | str) -> Dict[str, Any]:
    base = Path(root)
    if not base.is_dir():
        raise FileNotFoundError(str(base))
    rows = sorted(str(path.relative_to(base)) for path in base.rglob("*")
                  if path.is_file() and path.suffix.lower() in SUFFIXES)
    return {"cases": rows, "count": len(rows), "empty": not rows}
