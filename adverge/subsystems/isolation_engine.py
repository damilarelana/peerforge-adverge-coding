"""Workspace isolation (Part 33, Part 123).

Runs work against a copy of a directory and reports exactly what changed:
created, modified, and deleted files, with hashes. The source tree is never
touched, so a failed attempt cannot leak into the next one.
"""
from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from adverge.security.canonical import sha256_hex

SKIP = {"__pycache__", ".git", ".venv", "node_modules"}


@dataclass
class ChangeSet:
    created: List[str] = field(default_factory=list)
    modified: List[str] = field(default_factory=list)
    deleted: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {"created": self.created, "modified": self.modified,
                "deleted": self.deleted, "changed": bool(
                    self.created or self.modified or self.deleted)}


def _snapshot(root: Path) -> Dict[str, str]:
    rows: Dict[str, str] = {}
    for path in root.rglob("*"):
        if not path.is_file() or any(part in SKIP for part in path.parts):
            continue
        rows[str(path.relative_to(root))] = sha256_hex(path.read_bytes())
    return rows


def run(worker: Callable[[Path], Any], source: Path | str,
        workspace: Path | str) -> Dict[str, Any]:
    """Copy ``source`` to ``workspace``, run ``worker(workspace)``, diff."""
    src, dst = Path(source), Path(workspace)
    if not src.is_dir():
        raise FileNotFoundError("source is not a directory: %s" % src)
    source_before = _snapshot(src)
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(*SKIP))
    before = _snapshot(dst)
    result: Dict[str, Any] = {"ok": False, "error": "", "value": None}
    try:
        result["value"] = worker(dst)
        result["ok"] = True
    except Exception as exc:
        result["error"] = "%s: %s" % (type(exc).__name__, exc)
    after = _snapshot(dst)
    changes = ChangeSet(
        created=sorted(set(after) - set(before)),
        modified=sorted(path for path in set(after) & set(before)
                        if after[path] != before[path]),
        deleted=sorted(set(before) - set(after)))
    result["changes"] = changes.as_dict()
    result["source_untouched"] = _snapshot(src) == source_before
    return result
