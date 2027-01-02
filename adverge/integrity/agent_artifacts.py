"""Agent artifact manifests (Part 31, Part 123).

Verifies that every artifact an agent reports actually exists and matches the
hash and size it claimed. A missing or changed artifact is a failed manifest;
the report names it.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, Mapping

from adverge.security.canonical import sha256_hex


def verify(root: Path | str, manifest: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    base = Path(root)
    results = []
    for entry in manifest:
        name = str(entry.get("path", ""))
        target = base / name
        if not name or not target.is_file():
            results.append({"path": name, "ok": False, "problem": "missing"})
            continue
        data = target.read_bytes()
        expected_hash = entry.get("sha256")
        expected_size = entry.get("bytes")
        if expected_hash and sha256_hex(data) != expected_hash:
            results.append({"path": name, "ok": False, "problem": "hash mismatch"})
            continue
        if expected_size is not None and len(data) != int(expected_size):
            results.append({"path": name, "ok": False, "problem": "size mismatch"})
            continue
        results.append({"path": name, "ok": True, "bytes": len(data)})
    failed = [row for row in results if not row["ok"]]
    return {"artifacts": len(results), "failed": failed,
            "ok": bool(results) and not failed, "results": results}


def build(root: Path | str, paths: Iterable[str]) -> Dict[str, Any]:
    base = Path(root)
    rows = {}
    for name in paths:
        target = base / name
        if not target.is_file():
            raise FileNotFoundError(str(target))
        data = target.read_bytes()
        rows[name] = {"path": name, "bytes": len(data),
                      "sha256": sha256_hex(data)}
    return {"artifacts": rows, "count": len(rows)}
