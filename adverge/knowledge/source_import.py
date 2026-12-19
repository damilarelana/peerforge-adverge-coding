"""Import a directory into the curated source store (Part 347).

Every file is read, extracted, and added with a content hash. A file that
cannot be read is reported as unreadable — it is not skipped silently, and the
import continues so one bad file does not stop the batch.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from adverge.knowledge.source_extract import extract
from adverge.knowledge.source_store import SourceError, SourceStore

SUFFIXES = (".md", ".txt", ".html", ".htm", ".json", ".yaml", ".yml", ".csv")


def import_directory(directory: Path | str, *, store: Optional[SourceStore] = None,
                     limit: int = 500) -> Dict[str, Any]:
    root = Path(directory)
    if not root.is_dir():
        raise FileNotFoundError("not a directory: %s" % root)
    store = store or SourceStore()
    added: List[Dict[str, Any]] = []
    skipped: List[Dict[str, Any]] = []
    for path in sorted(root.rglob("*"))[:max(1, int(limit))]:
        if not path.is_file() or path.suffix.lower() not in SUFFIXES:
            continue
        try:
            raw = path.read_bytes()
        except OSError as exc:
            skipped.append({"path": str(path), "reason": type(exc).__name__})
            continue
        extraction = extract(raw)
        if not extraction["text"].strip():
            skipped.append({"path": str(path), "reason": "empty"})
            continue
        try:
            row = store.add(url="file://" + str(path.resolve()),
                            title=path.name, text=extraction["text"],
                            tags=["import"])
        except SourceError as exc:
            skipped.append({"path": str(path), "reason": str(exc)})
            continue
        added.append({"path": str(path), "id": row["id"],
                      "chars": extraction["chars"],
                      "patterns": len(extraction["patterns"])})
    return {"directory": str(root), "added": added, "skipped": skipped,
            "count": len(added), "imported": bool(added)}
