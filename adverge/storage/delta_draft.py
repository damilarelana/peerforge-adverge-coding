"""Delta drafts (Parts 321, 330): store a revision as a patch, not a copy.

A delta carries the base hash, the revision hash, and a unified diff. Applying
it to a different base is refused, so a stale patch cannot silently overwrite a
newer draft.
"""
from __future__ import annotations

import difflib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict

from adverge.security.canonical import sha256_hex


class DeltaError(ValueError):
    """The base does not match, or the patch does not apply."""


@dataclass(frozen=True)
class Delta:
    base_hash: str
    revision_hash: str
    patch: str

    def as_dict(self) -> Dict[str, Any]:
        return {"base_hash": self.base_hash,
                "revision_hash": self.revision_hash, "patch": self.patch}

    def save(self, path: Path | str) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(self.as_dict(), indent=2), encoding="utf-8")
        return target

    @classmethod
    def load(cls, path: Path | str) -> "Delta":
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(payload["base_hash"], payload["revision_hash"], payload["patch"])


def make_delta(base: str, revision: str, *, name: str = "draft") -> Delta:
    patch = "".join(difflib.unified_diff(
        base.splitlines(keepends=True), revision.splitlines(keepends=True),
        fromfile="a/%s" % name, tofile="b/%s" % name))
    return Delta(sha256_hex(base), sha256_hex(revision), patch)


def apply_delta(base: str, delta: Delta) -> str:
    if sha256_hex(base) != delta.base_hash:
        raise DeltaError("base hash mismatch: patch was made against another draft")
    # difflib has no patch applier; parse the unified diff explicitly.
    revision = _apply_unified(base, delta.patch)
    if sha256_hex(revision) != delta.revision_hash:
        raise DeltaError("revision hash mismatch after applying the patch")
    return revision


def _apply_unified(base: str, patch: str) -> str:
    source = base.splitlines(keepends=True)
    output = []
    cursor = 0
    for line in patch.splitlines(keepends=True):
        if line.startswith("--- ") or line.startswith("+++ "):
            continue
        if line.startswith("@@"):
            header = line.split("@@")[1].strip()
            old = header.split()[0]
            start = int(old.lstrip("-").split(",")[0])
            cursor = max(0, start - 1)
            continue
        if line.startswith("-"):
            cursor += 1
        elif line.startswith("+"):
            output.append(line[1:])
        elif line.startswith(" "):
            output.append(source[cursor] if cursor < len(source) else line[1:])
            cursor += 1
    if cursor < len(source):
        output.extend(source[cursor:])
    return "".join(output)