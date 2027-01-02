"""Integrity-safe flush (Part 123).

Writes staged content only if the on-disk hash still matches the hash the
content was derived from. A mismatch aborts the whole flush, so a conflicting
file never leaves a half-written tree.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Mapping

from adverge.security.canonical import sha256_hex


def flush(root: Path | str, staged: Mapping[str, Mapping[str, Any]]) -> Dict[str, Any]:
    base = Path(root)
    if not base.is_dir():
        raise FileNotFoundError(str(base))
    problems = []
    for name, entry in staged.items():
        target = base / name
        expected = entry.get("base_hash")
        current = sha256_hex(target.read_bytes()) if target.is_file() else ""
        if expected and current != expected:
            problems.append({"path": name, "problem": "base changed",
                             "expected": expected, "found": current})
    if problems:
        return {"written": [], "problems": problems, "ok": False}
    written = []
    for name, entry in staged.items():
        target = base / name
        target.parent.mkdir(parents=True, exist_ok=True)
        content = entry.get("content", b"")
        target.write_bytes(content if isinstance(content, bytes) else str(content).encode())
        written.append(name)
    return {"written": written, "problems": [], "ok": True}
