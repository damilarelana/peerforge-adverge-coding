"""Lexical reranker (Part 37, Part 231).

BM25 over already-retrieved passages, with no model and no network. The point is
not to beat a neural reranker; it is to make the retrieval order reproducible
and to expose the score so a caller can abstain when nothing matches.
"""
from __future__ import annotations

import math
import re
from typing import Any, Dict, Iterable, List, Mapping, Sequence

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "then",
    "when", "will", "have", "your", "should", "which", "they", "them",
    "are", "was", "were", "been", "being", "not", "but", "you", "its",
}


def tokenize(text: str) -> List[str]:
    return [word for word in re.findall(r"[a-z0-9_]{2,}", (text or "").lower())
            if word not in STOPWORDS]


def bm25(documents: Sequence[Sequence[str]], query: Sequence[str], *,
         k1: float = 1.2, b: float = 0.75) -> List[float]:
    if not documents:
        return []
    lengths = [max(1, len(document)) for document in documents]
    average = sum(lengths) / len(lengths)
    document_frequency: Dict[str, int] = {}
    for document in documents:
        for term in set(document):
            document_frequency[term] = document_frequency.get(term, 0) + 1
    total = len(documents)
    scores = []
    for document, length in zip(documents, lengths):
        score = 0.0
        frequencies: Dict[str, int] = {}
        for term in document:
            frequencies[term] = frequencies.get(term, 0) + 1
        for term in query:
            frequency = frequencies.get(term, 0)
            if not frequency:
                continue
            df = document_frequency.get(term, 0)
            idf = math.log(1.0 + (total - df + 0.5) / (df + 0.5))
            numerator = frequency * (k1 + 1)
            denominator = frequency + k1 * (1 - b + b * length / average)
            score += idf * numerator / denominator
        scores.append(round(score, 6))
    return scores


def rerank(query: str, passages: Iterable[Mapping[str, Any]], *,
           top_k: int = 5) -> List[Dict[str, Any]]:
    rows = [dict(passage) for passage in passages]
    if top_k < 1:
        raise ValueError("top_k must be >= 1")
    query_terms = tokenize(query)
    documents = [tokenize(str(row.get("text", ""))) for row in rows]
    scores = bm25(documents, query_terms)
    ranked = []
    for index, row in enumerate(rows):
        row["score"] = scores[index] if index < len(scores) else 0.0
        ranked.append(row)
    ranked.sort(key=lambda row: (-row["score"], str(row.get("id", row.get("text", "")))))
    return ranked[:top_k]


def best_score(query: str, passages: Iterable[Mapping[str, Any]]) -> float:
    ranked = rerank(query, passages, top_k=1)
    return float(ranked[0]["score"]) if ranked else 0.0