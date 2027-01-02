"""Episodic memory (Part 37, Part 43).

What happened, when, and how it turned out. Recall is a deterministic blend of
recency and relevance; an episode whose timestamp cannot be parsed is kept but
scored as old, never silently treated as fresh.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from adverge import timeutil
from adverge.knowledge.reranker import tokenize

HALF_LIFE_DAYS = 30.0


@dataclass
class Episode:
    id: str
    task_id: str
    summary: str
    outcome: str = "unknown"
    ts: str = field(default_factory=timeutil.iso)
    tags: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "task_id": self.task_id, "summary": self.summary,
                "outcome": self.outcome, "ts": self.ts, "tags": list(self.tags)}


class EpisodicMemory:
    def __init__(self, *, max_episodes: int = 1000):
        if max_episodes < 1:
            raise ValueError("max_episodes must be >= 1")
        self.max_episodes = max_episodes
        self._episodes: List[Episode] = []

    def add(self, episode: Episode) -> Episode:
        if any(existing.id == episode.id for existing in self._episodes):
            raise ValueError("episode already stored: %s" % episode.id)
        self._episodes.append(episode)
        if len(self._episodes) > self.max_episodes:
            self._episodes.pop(0)
        return episode

    def __len__(self) -> int:
        return len(self._episodes)

    def recall(self, query: str, *, limit: int = 5,
               now: Optional[float] = None) -> List[Dict[str, Any]]:
        terms = set(tokenize(query))
        current = float(now if now is not None else time.time())
        scored = []
        for episode in self._episodes:
            overlap = len(terms & set(tokenize(episode.summary + " " + " ".join(episode.tags))))
            relevance = overlap / len(terms) if terms else 0.0
            try:
                age_days = max(0.0, (current - timeutil.parse(episode.ts).timestamp()) / 86400.0)
            except (ValueError, TypeError):
                age_days = 3650.0
            recency = math.pow(0.5, age_days / HALF_LIFE_DAYS)
            score = round(0.7 * relevance + 0.3 * recency, 6)
            scored.append((score, episode.id, episode))
        scored.sort(key=lambda row: (-row[0], row[1]))
        return [{**row[2].as_dict(), "score": row[0]} for row in scored[:max(1, limit)]]

    def outcomes(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for episode in self._episodes:
            counts[episode.outcome] = counts.get(episode.outcome, 0) + 1
        return dict(sorted(counts.items()))
