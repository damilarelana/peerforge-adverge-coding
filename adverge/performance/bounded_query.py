"""Bounded queries with opaque cursors (Part 215).

A query over an unbounded store is a latency bug waiting for data. This helper
caps both the page size and the total rows, and returns a cursor that encodes
only an offset — no state, no memory growth, no hidden deep copy.
"""
from __future__ import annotations

import base64
import json
from typing import Any, Dict, List, Optional, Sequence


class QueryLimit(ValueError):
    """A page size or cursor is outside the declared bounds."""


def _encode(offset: int) -> str:
    return base64.urlsafe_b64encode(json.dumps({"o": int(offset)}).encode()).decode()


def _decode(cursor: str) -> int:
    try:
        payload = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
        offset = int(payload["o"])
    except Exception as exc:
        raise QueryLimit("invalid cursor") from exc
    if offset < 0:
        raise QueryLimit("invalid cursor offset")
    return offset


def page(rows: Sequence[Any], *, page_size: int = 50, max_page: int = 200,
         cursor: Optional[str] = None, max_rows: int = 1000) -> Dict[str, Any]:
    if page_size < 1 or page_size > max_page:
        raise QueryLimit("page_size must be 1..%d" % max_page)
    if max_rows < page_size:
        raise QueryLimit("max_rows is smaller than page_size")
    offset = _decode(cursor) if cursor else 0
    if offset >= max_rows:
        return {"rows": [], "next_cursor": None, "offset": offset,
                "total": min(len(rows), max_rows), "truncated": len(rows) > max_rows}
    window = rows[offset:min(offset + page_size, max_rows)]
    next_offset = offset + len(window)
    done = next_offset >= min(len(rows), max_rows)
    return {
        "rows": list(window),
        "next_cursor": None if done else _encode(next_offset),
        "offset": offset,
        "total": min(len(rows), max_rows),
        "truncated": len(rows) > max_rows,
    }