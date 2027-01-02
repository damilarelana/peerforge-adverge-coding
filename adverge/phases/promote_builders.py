"""Promote builder artifacts (Part 33, Part 123).

Builder output is promoted only when every declared file exists, is non-empty,
and sits under the workspace root. The manifest records sizes and a hash per
file so a later reader can verify what was promoted.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, Mapping, Optional

from adverge.security.canonical import sha256_hex


def promote(root: Path | str, paths: Iterable[str], *,
            manifest: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    base = Path(root).resolve()
    rows: Dict[str, Any] = {}
    problems = []
    for name in paths:
        target = (base / name).resolve()
        if base not in target.parents and target != base:
            problems.append({"path": name, "problem": "escapes the workspace"})
            continue
        if not target.is_file():
            problems.append({"path": name, "problem": "missing"})
            continue
        data = target.read_bytes()
        if not data:
            problems.append({"path": name, "problem": "empty"})
            continue
        rows[name] = {"bytes": len(data), "sha256": sha256_hex(data)}
    record = dict(manifest or {})
    record.update({"files": rows, "count": len(rows), "problems": problems,
                   "ok": bool(rows) and not problems})
    return record
