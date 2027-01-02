"""Context builder (Part 12.41, Part 245).

Builds a context payload under a token budget: files are included by priority
until the budget is spent, and a file that does not fit is reported as omitted
rather than truncated mid-line and passed off as complete.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional

CHARS_PER_TOKEN = 4


@dataclass
class Context:
    text: str
    tokens: int
    included: List[str] = field(default_factory=list)
    omitted: List[Dict[str, str]] = field(default_factory=list)
    budget: int = 0

    def as_dict(self) -> Dict[str, Any]:
        return {"text": self.text, "tokens": self.tokens,
                "included": list(self.included), "omitted": list(self.omitted),
                "budget": self.budget,
                "within_budget": self.tokens <= self.budget}


def estimate_tokens(text: str) -> int:
    return max(1, (len(text) + CHARS_PER_TOKEN - 1) // CHARS_PER_TOKEN)


def build(sources: Iterable[Mapping[str, Any]], *, budget: int = 8000,
          header: str = "") -> Context:
    if budget < 1:
        raise ValueError("budget must be >= 1")
    blocks: List[str] = []
    included: List[str] = []
    omitted: List[Dict[str, str]] = []
    used = estimate_tokens(header) if header else 0
    ordered = sorted(sources, key=lambda row: (-float(row.get("priority", 0)),
                                               str(row.get("path", ""))))
    for source in ordered:
        path = str(source.get("path", "?"))
        body = str(source.get("text", ""))
        if not body:
            omitted.append({"path": path, "reason": "empty"})
            continue
        cost = estimate_tokens(body) + estimate_tokens(path)
        if used + cost > budget:
            omitted.append({"path": path, "reason": "budget (%d tokens needed)" % cost})
            continue
        blocks.append("## %s\n%s" % (path, body))
        included.append(path)
        used += cost
    text = "\n\n".join(([header] if header else []) + blocks)
    return Context(text=text, tokens=used, included=included,
                   omitted=omitted, budget=budget)
