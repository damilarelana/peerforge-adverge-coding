"""Group-experience index (Part 49).

An inverted index over group-experience entries with bounded postings. Lookup
returns entries that share a term, ranked by the number of matching terms and
then by support; an empty query returns nothing rather than everything.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Set

from adverge.knowledge.reranker import tokenize

MAX_POSTINGS = 500


class GEAIndex:
    def __init__(self):
        self._postings: Dict[str, Set[int]] = {}
        self._entries: List[Dict[str, Any]] = []

    def add(self, entry: Mapping[str, Any]) -> int:
        record_id = len(self._entries)
        self._entries.append(dict(entry))
        text = " ".join(str(entry.get(key, "")) for key in
                        ("title", "text", "category", "id"))
        for term in set(tokenize(text)):
            bucket = self._postings.setdefault(term, set())
            if len(bucket) >= MAX_POSTINGS:
                continue
            bucket.add(record_id)
        return record_id

    def __len__(self) -> int:
        return len(self._entries)

    def search(self, query: str, *, limit: int = 10) -> List[Dict[str, Any]]:
        terms = set(tokenize(query))
        if not terms:
            return []
        scores: Dict[int, int] = {}
        for term in terms:
            for record_id in self._postings.get(term, ()):
                scores[record_id] = scores.get(record_id, 0) + 1
        ranked = sorted(scores.items(), key=lambda row: (-row[1], row[0]))
        out = []
        for record_id, hits in ranked[:max(1, limit)]:
            row = dict(self._entries[record_id])
            row["hits"] = hits
            out.append(row)
        return out

    def terms(self) -> List[str]:
        return sorted(self._postings)

    def stats(self) -> Dict[str, int]:
        return {"entries": len(self._entries), "terms": len(self._postings),
                "postings": sum(len(bucket) for bucket in self._postings.values())}
