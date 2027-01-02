"""Atomic commits (Part 220, Part 356).

A file is either the old content or the new content, never half of each. The
commit writes a temporary file in the same directory, fsyncs, and renames. The
returned hash is what a receipt should record.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

from adverge import timeutil
from adverge.security.canonical import sha256_hex


class CommitError(RuntimeError):
    """A write could not be completed atomically."""


def atomic_write(path: Path | str, data: bytes | str, *,
                 mode: int = 0o644) -> Dict[str, Any]:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = data.encode("utf-8") if isinstance(data, str) else bytes(data)
    fd, tmp = tempfile.mkstemp(dir=str(target.parent), prefix=".commit-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, target)
    except OSError as exc:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise CommitError("atomic write failed for %s: %s" % (target, exc)) from exc
    return {"path": str(target), "sha256": sha256_hex(payload),
            "bytes": len(payload), "ts": timeutil.iso()}


def verify(path: Path | str, expected_sha256: str) -> Dict[str, Any]:
    target = Path(path)
    if not target.exists():
        return {"ok": False, "reason": "missing"}
    current = sha256_hex(target.read_bytes())
    return {"ok": current == expected_sha256, "current": current,
            "expected": expected_sha256}


def commit_manifest(entries: Mapping[Path | str, bytes | str], *,
                    manifest: Optional[Path | str] = None) -> Dict[str, Any]:
    """Write every entry, then a manifest that records the written hashes.

    Each file is atomic; the manifest is written last so a partial commit is
    detectable (an entry on disk with no manifest row).
    """
    written = []
    for path, data in entries.items():
        written.append(atomic_write(path, data))
    report = {"ts": timeutil.iso(), "files": written, "count": len(written)}
    if manifest is not None:
        atomic_write(manifest, json.dumps(report, indent=2, sort_keys=True))
        report["manifest"] = str(manifest)
    return report


def verify_manifest(manifest: Path | str) -> Dict[str, Any]:
    payload = json.loads(Path(manifest).read_text(encoding="utf-8"))
    rows = []
    for entry in payload.get("files", []):
        check = verify(entry["path"], entry["sha256"])
        rows.append({"path": entry["path"], **check})
    return {"ok": all(row["ok"] for row in rows) and bool(rows),
            "files": rows, "count": len(rows)}