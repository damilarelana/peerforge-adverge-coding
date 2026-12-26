"""Curated source store (Part 347).

The curated corpus is a JSONL index plus content-addressed receipts. A source is
never deleted silently: ``tombstone`` keeps the row, marks it, and records why.
Paths are contained under the store root so an id cannot become a traversal.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from adverge import timeutil
from adverge.security.canonical import sha256_hex
from adverge.security.host_enforcement import resolve_within

STATUSES = ("curated", "discovered", "tombstone")


class SourceError(ValueError):
    """Invalid source record or unknown id."""


class SourceStore:
    def __init__(self, root: Path | str | None = None):
        if root is None:
            from adverge.state_paths import knowledge_dir

            root = knowledge_dir("adverge/knowledge") / "sources"
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.index = self.root / "index.jsonl"
        self.blobs = self.root / "blobs"
        self.receipts = self.root / "receipts"
        for directory in (self.blobs, self.receipts):
            directory.mkdir(exist_ok=True)

    # ------------------------------------------------------------- reading
    def rows(self) -> List[Dict[str, Any]]:
        if not self.index.exists():
            return []
        out = []
        for line in self.index.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
        return out

    def get(self, source_id: str) -> Optional[Dict[str, Any]]:
        rows = self.rows()
        for row in reversed(rows):
            if row.get("id") == source_id:
                return row
        return None

    def list(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        rows = [row for row in self.rows()
                if status is None or row.get("status") == status]
        return sorted(rows, key=lambda row: (str(row.get("added_at", "")),
                                             str(row.get("id", ""))))

    # ------------------------------------------------------------- writing
    def add(self, *, url: str, title: str = "", text: str = "",
            tags: Optional[List[str]] = None, status: str = "curated") -> Dict[str, Any]:
        if status not in STATUSES:
            raise SourceError("unknown status: %s" % status)
        if not url:
            raise SourceError("url is required")
        if self._find_by_url(url):
            raise SourceError("source already present: %s" % url)
        blob_hash = sha256_hex(text) if text else ""
        source_id = sha256_hex({"url": url})[:16]
        row = {"id": source_id, "url": url, "title": title,
               "status": status, "tags": sorted(set(tags or [])),
               "sha256": blob_hash, "added_at": timeutil.iso(),
               "chars": len(text)}
        if text:
            blob = resolve_within(self.blobs / (blob_hash + ".txt"), [self.root])
            blob.write_text(text, encoding="utf-8")
            receipt = resolve_within(self.receipts / (source_id + ".json"),
                                     [self.root])
            receipt.write_text(json.dumps({"source_id": source_id,
                                           "sha256": blob_hash,
                                           "url": url,
                                           "ts": row["added_at"]}, indent=2),
                               encoding="utf-8")
        with self.index.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
        return row

    def update(self, source_id: str, *, title: Optional[str] = None,
               tags: Optional[List[str]] = None) -> Dict[str, Any]:
        """Edit the human-facing fields; the stored body is immutable."""
        row = self.get(source_id)
        if row is None:
            raise SourceError("unknown source: %s" % source_id)
        updated = dict(row)
        if title is not None:
            updated["title"] = str(title).strip()[:200]
        if tags is not None:
            updated["tags"] = sorted({str(tag).strip() for tag in tags
                                      if str(tag).strip()})
        updated["updated_at"] = timeutil.iso()
        self._rewrite(updated)
        return updated

    def set_status(self, source_id: str, status: str) -> Dict[str, Any]:
        if status not in STATUSES:
            raise SourceError("unknown status: %s" % status)
        row = self.get(source_id)
        if row is None:
            raise SourceError("unknown source: %s" % source_id)
        updated = dict(row, status=status, updated_at=timeutil.iso())
        self._rewrite(updated)
        return updated

    def tombstone(self, source_id: str, reason: str) -> Dict[str, Any]:
        if not str(reason).strip():
            raise SourceError("a tombstone reason is required")
        row = self.get(source_id)
        if row is None:
            raise SourceError("unknown source: %s" % source_id)
        updated = dict(row, status="tombstone", tombstone_reason=reason,
                       tombstoned_at=timeutil.iso())
        self._rewrite(updated)
        return updated

    def _rewrite(self, replacement: Dict[str, Any]) -> None:
        rows = [replacement if row.get("id") == replacement.get("id") else row
                for row in self.rows()]
        tmp = self.index.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(row, sort_keys=True) + "\n"
                               for row in rows), encoding="utf-8")
        os.replace(tmp, self.index)

    def _find_by_url(self, url: str) -> Optional[Dict[str, Any]]:
        for row in reversed(self.rows()):
            if row.get("url") == url and row.get("status") != "tombstone":
                return row
        return None

    def text(self, source_id: str) -> str:
        row = self.get(source_id)
        if row is None:
            raise SourceError("unknown source: %s" % source_id)
        if not row.get("sha256"):
            return ""
        blob = resolve_within(self.blobs / (row["sha256"] + ".txt"), [self.root])
        return blob.read_text(encoding="utf-8") if blob.exists() else ""