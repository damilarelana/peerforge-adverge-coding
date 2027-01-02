"""Snapshot, fork, and flush (Part 123, Part 72).

Takes a hash snapshot, lets a writer stage changes, and flushes only if the
base has not moved. A conflict is reported with both hashes; nothing is
overwritten on a conflict.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional

from adverge.security.canonical import sha256_hex

STATE = ".peerforge-fork.json"


@dataclass
class Snapshot:
    root: Path
    hashes: Dict[str, str] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {"root": str(self.root), "files": len(self.hashes)}


def _hash_file(path: Path) -> str:
    return sha256_hex(path.read_bytes())


def snapshot(root: Path | str, *, skip: Optional[List[str]] = None) -> Snapshot:
    base = Path(root)
    if not base.is_dir():
        raise FileNotFoundError(str(base))
    ignored = set(skip or []) | {STATE}
    hashes: Dict[str, str] = {}
    for path in base.rglob("*"):
        if path.is_file() and path.name not in ignored:
            hashes[str(path.relative_to(base))] = _hash_file(path)
    return Snapshot(base, hashes)


def flush(snapshot_row: Snapshot, changes: Mapping[str, bytes], *,
          allow_add: bool = True) -> Dict[str, Any]:
    """Write staged changes if the base is unchanged; report conflicts."""
    current = snapshot(snapshot_row.root)
    conflicts = []
    for name, content in changes.items():
        before = snapshot_row.hashes.get(name)
        after = current.hashes.get(name)
        if before is None and after is not None and not allow_add:
            conflicts.append({"file": name, "reason": "new file not allowed"})
        elif before is not None and after is None:
            conflicts.append({"file": name, "reason": "deleted since fork"})
        elif before is not None and after is not None and before != after:
            conflicts.append({"file": name, "reason": "modified since fork",
                              "expected": before, "found": after})
    if conflicts:
        return {"flushed": [], "conflicts": conflicts, "ok": False}
    written = []
    for name, content in changes.items():
        target = snapshot_row.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        written.append(name)
    return {"flushed": written, "conflicts": [], "ok": True,
            "snapshot": snapshot(snapshot_row.root).as_dict()}
