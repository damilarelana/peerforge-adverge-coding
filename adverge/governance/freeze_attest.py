"""Freeze attestation (Part 350, Part 352).

Attests that a surface is frozen: the declared files exist and their hashes match
the attestation. A mismatch means the freeze is broken and is reported as such.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, Mapping

from adverge.security.canonical import sha256_hex


def attest(root: Path | str, expected: Mapping[str, str]) -> Dict[str, Any]:
    base = Path(root)
    problems = []
    checked = 0
    for name, digest in sorted(expected.items()):
        target = base / name
        if not target.is_file():
            problems.append({"file": name, "problem": "missing"})
            continue
        checked += 1
        if sha256_hex(target.read_bytes()) != digest:
            problems.append({"file": name, "problem": "hash changed"})
    return {"checked": checked, "problems": problems, "ok": not problems
            and bool(expected)}
