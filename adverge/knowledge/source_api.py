"""Source API facade (Part 347).

A thin, typed read/write surface over the curated source store for callers that
should not import the store directly (the service, the MCP tools, the CLI). It
does not widen the store's rules: validation, tombstones, and containment stay in
`source_store`.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from adverge.knowledge.source_store import SourceError, SourceStore


class SourceAPI:
    def __init__(self, root: Path | str | None = None):
        self.store = SourceStore(root) if root else SourceStore()

    def list(self, *, status: Optional[str] = None,
             limit: int = 50) -> Dict[str, Any]:
        rows = self.store.list(status=status)[:max(1, int(limit))]
        return {"items": rows, "count": len(rows),
                "observed": True, "status": status or "any"}

    def get(self, source_id: str) -> Dict[str, Any]:
        row = self.store.get(source_id)
        if row is None:
            raise KeyError("source not found: %s" % source_id)
        return row

    def add(self, *, url: str, title: str = "", text: str = "",
            tags: Optional[List[str]] = None) -> Dict[str, Any]:
        if not str(url).startswith(("http://", "https://", "file://", "paste://")):
            raise SourceError("unsupported source scheme: %s" % url)
        return self.store.add(url=url, title=title, text=text, tags=tags)

    def tombstone(self, source_id: str, reason: str) -> Dict[str, Any]:
        return self.store.tombstone(source_id, reason)

    def text(self, source_id: str) -> str:
        return self.store.text(source_id)

    def summary(self) -> Dict[str, Any]:
        rows = self.store.list()
        by_status: Dict[str, int] = {}
        for row in rows:
            by_status[row.get("status", "unknown")] = \
                by_status.get(row.get("status", "unknown"), 0) + 1
        return {"total": len(rows), "by_status": dict(sorted(by_status.items()))}
