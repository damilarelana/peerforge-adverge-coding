"""Selective memory loading (Part 37) — bounded, category-aware retrieval."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, List, Mapping

MEMORY_DIR = Path(__file__).resolve().parent.parent / "memory"
MAX_TOKENS = 4096
MAX_INDEX_ENTRIES = 6
MIN_CONFIDENCE = 0.6


def _tokens(text: str) -> int:
    return len(text) // 4


def _parse_index(path: Path) -> List[dict]:
    """Block-style entries from MEMORY_INDEX.yaml, without a YAML dependency."""
    if not path.is_file():
        return []
    rows: List[dict] = []
    current: dict = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if stripped.startswith("- id:"):
            if current.get("id") and current.get("text"):
                rows.append(current)
            current = {"id": stripped.split(":", 1)[1].strip()}
            continue
        if not current:
            continue
        field, _, value = stripped.partition(":")
        value = value.strip().strip("\"'")
        if field in ("title", "category", "text", "state", "tags"):
            current[field] = value
        elif field == "confidence":
            try:
                current["confidence"] = float(value)
            except ValueError:
                current["confidence"] = 0.0
    if current.get("id") and current.get("text"):
        rows.append(current)
    return rows


def _index_chunks(memory_dir: Path, task_description: str, category: str,
                  budget_tokens: int) -> List[str]:
    terms = set(relevant_terms(task_description, limit=24))
    if not terms:
        return []
    scored: List[tuple] = []
    for entry in _parse_index(Path(memory_dir) / "MEMORY_INDEX.yaml"):
        state = str(entry.get("state") or "accepted").lower()
        if state == "superseded" or float(entry.get("confidence") or 0) < MIN_CONFIDENCE:
            continue
        if category and entry.get("category") and entry["category"] != category:
            continue
        haystack = " ".join(str(entry.get(key) or "") for key in
                             ("title", "tags", "text")).lower()
        overlap = sum(1 for term in terms if term in haystack)
        if overlap:
            scored.append((overlap, float(entry.get("confidence") or 0), entry))
    scored.sort(key=lambda row: (row[0], row[1]), reverse=True)
    chunks: List[str] = []
    used = 0
    for _score, _confidence, entry in scored[:MAX_INDEX_ENTRIES]:
        state = str(entry.get("state") or "accepted").lower()
        text = str(entry.get("text") or "").strip()
        title = str(entry.get("title") or entry.get("id") or "").strip()
        chunk = "- [%s · %.2f] %s — %s" % (
            state, float(entry.get("confidence") or 0), title, text)
        cost = _tokens(chunk)
        if used + cost > budget_tokens:
            continue
        chunks.append(chunk)
        used += cost
    return chunks


class SelectiveMemoryLoader:
    """Loads memory files in priority order until the token budget is spent."""

    def __init__(self, memory_dir: Path | None = None):
        self.memory_dir = Path(memory_dir) if memory_dir else MEMORY_DIR

    def candidates(self, category: str = "") -> List[Path]:
        names = ["SKILLS.md", "CONSTRAINTS.md", "KNOWLEDGE.md", "STORY.md"]
        paths = [self.memory_dir / name for name in names]
        if category:
            paths += [self.memory_dir / "rules" / ("%s.md" % category)]
        return [path for path in paths if path.exists()]

    def load_for_task(self, task_description: str, *,
                      category: str = "", max_tokens: int = MAX_TOKENS) -> str:
        chunks: List[str] = []
        used = 0
        for path in self.candidates(category):
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError):
                continue
            cost = _tokens(text)
            if used + cost > max_tokens:
                continue
            chunks.append("<!-- %s -->\n%s" % (path.name, text.strip()))
            used += cost
        index_chunks = _index_chunks(self.memory_dir, task_description, category,
                                      max_tokens - used)
        if index_chunks:
            chunks.append("<!-- MEMORY_INDEX.yaml -->\n" + "\n".join(index_chunks))
        return "\n\n".join(chunks)


def relevant_terms(task_description: str, limit: int = 12) -> List[str]:
    words = re.findall(r"[a-zA-Z][a-zA-Z0-9_]{3,}", task_description.lower())
    stop = {"that", "with", "this", "from", "have", "will", "your", "into",
            "should", "which", "then", "when", "they", "them", "write"}
    seen: List[str] = []
    for word in words:
        if word not in stop and word not in seen:
            seen.append(word)
    return seen[:limit]