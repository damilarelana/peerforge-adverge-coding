"""Hierarchical compaction (Part 123, Part 245).

Compaction keeps the recent tail and the highest-relevance entries, and folds
everything else into a short extractive summary. The summary is explicitly a
summary: it names how many entries it replaced, so a reader can tell that the
detail is gone.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping


@dataclass
class CompactionResult:
    text: str
    kept: List[str]
    dropped: List[str]
    tokens: int
    summary_lines: int = 0

    def as_dict(self) -> Dict[str, Any]:
        return {"text": self.text, "kept": self.kept, "dropped": self.dropped,
                "tokens": self.tokens, "summary_lines": self.summary_lines}


def _tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _first_sentence(text: str, limit: int = 120) -> str:
    match = re.search(r"[.!?](\s|$)", text)
    sentence = text[:match.end()] if match else text
    return sentence.strip().replace("\n", " ")[:limit]


def compact(entries: Iterable[Mapping[str, Any]], *, max_tokens: int = 2000,
            keep_recent: int = 5, keep_top: int = 5) -> CompactionResult:
    if max_tokens < 16:
        raise ValueError("max_tokens must be >= 16")
    rows = [dict(entry) for entry in entries]
    if not rows:
        return CompactionResult("", [], [], 0)

    by_recency = rows[-keep_recent:] if keep_recent else []
    by_relevance = sorted(rows, key=lambda row: (-float(row.get("relevance", 0.0)),
                                                 str(row.get("id", ""))))[:keep_top]
    selected = []
    seen = set()
    for row in by_recency + by_relevance:
        key = str(row.get("id", len(selected)))
        if key in seen:
            continue
        seen.add(key)
        selected.append(row)

    kept: List[str] = []
    dropped: List[str] = []
    body_parts: List[str] = []
    used = 0
    for row in selected:
        text = str(row.get("text", ""))
        cost = _tokens(text)
        if used + cost > max_tokens:
            dropped.append(str(row.get("id", "?")))
            continue
        kept.append(str(row.get("id", "?")))
        body_parts.append("<!-- %s -->\n%s" % (row.get("id", "?"), text.strip()))
        used += cost

    excluded = [row for row in rows if str(row.get("id", "?")) not in set(kept)]
    summary = []
    for row in excluded:
        summary.append("- %s: %s" % (row.get("id", "?"),
                                     _first_sentence(str(row.get("text", "")))))
    text = "\n\n".join(body_parts)
    if summary:
        text += "\n\n## Compacted (%d entries)\n%s" % (len(summary), "\n".join(summary))
    return CompactionResult(text=text, kept=kept,
                            dropped=[str(row.get("id", "?")) for row in excluded],
                            tokens=_tokens(text), summary_lines=len(summary))