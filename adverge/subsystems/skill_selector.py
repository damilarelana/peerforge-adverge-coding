"""Skill selection (Part 12.41, Part 45).

Selects skills by declared tags, not by guessing from prose. A skill with no
matching tag is not selected, and the result says which tag matched so a reader
can disagree with the selection.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping, Optional

from adverge.knowledge.reranker import tokenize


@dataclass(frozen=True)
class Selection:
    name: str
    score: int
    matched: List[str]
    reason: str

    def as_dict(self) -> Dict[str, Any]:
        return {"name": self.name, "score": self.score,
                "matched": list(self.matched), "reason": self.reason}


def select(task: str, catalog: Iterable[Mapping[str, Any]], *,
           limit: int = 3) -> List[Selection]:
    terms = set(tokenize(task))
    if not terms:
        return []
    rows: List[Selection] = []
    for skill in catalog:
        name = str(skill.get("name", "")).strip()
        if not name:
            continue
        tags = {str(tag).lower() for tag in skill.get("tags", [])}
        keywords = {str(word).lower() for word in skill.get("keywords", [])}
        matched = sorted(terms & (tags | keywords))
        if not matched:
            continue
        rows.append(Selection(name, len(matched), matched,
                              "matched %s" % ", ".join(matched)))
    rows.sort(key=lambda row: (-row.score, row.name))
    return rows[:max(1, int(limit))]


def best(task: str, catalog: Iterable[Mapping[str, Any]]) -> Optional[Dict[str, Any]]:
    rows = select(task, catalog)
    return rows[0].as_dict() if rows else None
