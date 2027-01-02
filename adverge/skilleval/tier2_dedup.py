"""Skill tier 2 — deduplication (Part 64).

A near-duplicate skill is not a new skill. Similarity is token-set Jaccard over
name + description + body, and the decision is one of keep, merge, or reject
with the best match named. Nothing is deleted without naming the survivor.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Mapping

MIN_TOKENS = 8


def tokens(record: Mapping[str, Any]) -> set[str]:
    text = " ".join(str(record.get(key, "")) for key in
                    ("name", "description", "body")).lower()
    return set(re.findall(r"[a-z][a-z0-9_]{2,}", text))


def similarity(left: Mapping[str, Any], right: Mapping[str, Any]) -> float:
    a, b = tokens(left), tokens(right)
    if not a or not b:
        return 0.0
    return round(len(a & b) / len(a | b), 4)


def dedupe(candidate: Mapping[str, Any], existing: Iterable[Mapping[str, Any]], *,
           threshold: float = 0.8) -> Dict[str, Any]:
    best = None
    best_score = 0.0
    for row in existing:
        score = similarity(candidate, row)
        if score > best_score:
            best = row
            best_score = score
    if best is not None and best_score >= threshold:
        return {"tier": 2, "decision": "merge", "match": best.get("name", ""),
                "similarity": best_score, "ok": False}
    if len(tokens(candidate)) < MIN_TOKENS:
        return {"tier": 2, "decision": "reject", "reason": "too little signal",
                "match": "", "similarity": best_score, "ok": False}
    return {"tier": 2, "decision": "keep", "match": best.get("name", "") if best else "",
            "similarity": best_score, "ok": True}


def all_similar(candidate: Mapping[str, Any],
                existing: Iterable[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    rows = [{"name": row.get("name", ""),
             "similarity": similarity(candidate, row)} for row in existing]
    return sorted(rows, key=lambda row: (-row["similarity"], row["name"]))