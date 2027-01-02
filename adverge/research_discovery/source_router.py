"""Source routing (Part 60).

Routes a query to sources whose tags match. A source that does not cover the
query's kind is not used, and the routing names the sources it chose.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping


def route(query: str, sources: Iterable[Mapping[str, Any]], *,
          kind: str = "general") -> Dict[str, Any]:
    if not str(query).strip():
        raise ValueError("query is required")
    rows = []
    for source in sources:
        tags = {str(tag).lower() for tag in source.get("tags", [])}
        if kind.lower() in tags or "general" in tags:
            rows.append({"id": source.get("id"), "url": source.get("url"),
                         "trust": source.get("trust", "secondary")})
    rows.sort(key=lambda row: (row["trust"] != "primary", str(row["id"])))
    return {"query": query, "kind": kind, "sources": rows, "count": len(rows)}
