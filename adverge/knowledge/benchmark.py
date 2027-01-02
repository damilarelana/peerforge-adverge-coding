"""Retrieval benchmark (Part 35).

Measures ranked retrieval against labelled relevant ids: precision@k, recall@k,
and mean reciprocal rank. A query with no labels is excluded from the mean and
counted as unlabelled, so an unmeasured query cannot inflate the score.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Sequence, Set


@dataclass
class Query:
    text: str
    relevant: Set[str]

    def __post_init__(self) -> None:
        if not self.relevant:
            raise ValueError("a benchmark query needs at least one relevant id")


def precision_at_k(ranked: Sequence[str], relevant: Set[str], k: int) -> float:
    top = list(ranked)[:max(1, k)]
    if not top:
        return 0.0
    return round(sum(1 for item in top if item in relevant) / len(top), 4)


def recall_at_k(ranked: Sequence[str], relevant: Set[str], k: int) -> float:
    if not relevant:
        return 0.0
    top = set(list(ranked)[:max(1, k)])
    return round(len(top & relevant) / len(relevant), 4)


def reciprocal_rank(ranked: Sequence[str], relevant: Set[str]) -> float:
    for position, item in enumerate(ranked, start=1):
        if item in relevant:
            return round(1.0 / position, 6)
    return 0.0


def evaluate(queries: Iterable[Query], retrieve, *, k: int = 5) -> Dict[str, Any]:
    rows = []
    for query in queries:
        ranked = list(retrieve(query.text) or [])
        rows.append({"query": query.text,
                     "precision": precision_at_k(ranked, query.relevant, k),
                     "recall": recall_at_k(ranked, query.relevant, k),
                     "mrr": reciprocal_rank(ranked, query.relevant),
                     "returned": len(ranked)})
    if not rows:
        return {"queries": 0, "k": k, "precision": 0.0, "recall": 0.0,
                "mrr": 0.0, "ok": False, "rows": []}
    return {"queries": len(rows), "k": k,
            "precision": round(sum(row["precision"] for row in rows) / len(rows), 4),
            "recall": round(sum(row["recall"] for row in rows) / len(rows), 4),
            "mrr": round(sum(row["mrr"] for row in rows) / len(rows), 4),
            "ok": all(row["precision"] > 0 for row in rows), "rows": rows}
