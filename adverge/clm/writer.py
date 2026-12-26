"""CLM writer (Part 123).

Appends context-lifecycle marks with the fields a reader needs. A mark without a
kind is refused.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict


def write(path: Path | str, *, kind: str, detail: str) -> Dict[str, Any]:
    if not kind.strip():
        raise ValueError("kind is required")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    row = {"kind": kind, "detail": detail}
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")
    return row
