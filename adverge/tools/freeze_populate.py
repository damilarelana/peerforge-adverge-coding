"""Freeze population (Part 350).

Builds the hash manifest used by a freeze attestation. A missing file is an
error, so a freeze cannot omit a declared path silently.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable

from adverge.security.canonical import sha256_hex


def populate(root: Path | str, paths: Iterable[str]) -> Dict[str, Any]:
    base = Path(root)
    manifest: Dict[str, str] = {}
    missing = []
    for name in paths:
        target = base / name
        if not target.is_file():
            missing.append(name)
            continue
        manifest[name] = sha256_hex(target.read_bytes())
    return {"manifest": manifest, "count": len(manifest),
            "missing": missing, "ok": not missing and bool(manifest)}
