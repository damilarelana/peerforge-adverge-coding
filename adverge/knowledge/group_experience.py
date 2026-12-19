"""Group Experience Pool (Parts 43, 49) — shared lessons across tasks.

Entries are append-only JSONL; support strength is a bounded Bayesian-smoothed
proportion, so a pattern seen once never reaches 1.0.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from adverge import timeutil

DEFAULT_PATH = Path(__file__).resolve().parent / "group_experience.jsonl"
PRIOR = 2.0  # strength of the uniform prior


def support_strength(successes: int, attempts: int, prior: float = PRIOR) -> float:
    """(successes + 1) / (attempts + prior), clamped to (0, 1)."""
    attempts = int(attempts)
    successes = int(successes)
    if attempts < 0 or successes < 0 or successes > attempts:
        raise ValueError("invalid counts: successes=%d attempts=%d"
                         % (successes, attempts))
    return round((successes + 1.0) / (attempts + prior), 6)


class GroupExperience:
    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path) if path else DEFAULT_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, pattern_id: str, *, success: bool, task_id: str = "",
               category: str = "", detail: str = "") -> Dict[str, Any]:
        entry = {
            "id": pattern_id,
            "task_id": task_id,
            "category": category,
            "success": bool(success),
            "detail": detail[:1000],
            "ts": timeutil.iso(),
        }
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")
        return entry

    def entries(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        rows = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
        return rows

    def stats(self, pattern_id: str) -> Dict[str, Any]:
        rows = [row for row in self.entries() if row.get("id") == pattern_id]
        attempts = len(rows)
        successes = sum(1 for row in rows if row.get("success"))
        return {"id": pattern_id, "attempts": attempts, "successes": successes,
                "support_strength": support_strength(successes, attempts)}

    def ranked(self, minimum_attempts: int = 1) -> List[Dict[str, Any]]:
        ids = {row.get("id") for row in self.entries() if row.get("id")}
        stats = [self.stats(pattern_id) for pattern_id in sorted(ids)]
        stats = [row for row in stats if row["attempts"] >= minimum_attempts]
        return sorted(stats, key=lambda row: (-row["support_strength"],
                                              -row["attempts"], row["id"]))

    def record_many(self, rows: Iterable[Dict[str, Any]]) -> int:
        count = 0
        for row in rows:
            self.record(str(row.get("id", "unknown")),
                        success=bool(row.get("success")),
                        task_id=str(row.get("task_id", "")),
                        category=str(row.get("category", "")),
                        detail=str(row.get("detail", "")))
            count += 1
        return count