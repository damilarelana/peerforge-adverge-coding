"""Agent-initiated context compression (Part 12.41, COMP-1..2).

Compression is lossy by definition, so the loss is enumerated. Blocks marked
``must_keep`` are never dropped; if they do not fit, compression fails instead
of silently exceeding the budget or dropping a constraint.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List


class CompressionError(RuntimeError):
    """The must-keep set alone exceeds the budget."""


@dataclass
class Block:
    id: str
    text: str
    relevance: float = 0.5
    must_keep: bool = False

    @property
    def tokens(self) -> int:
        return max(1, len(self.text) // 4)


@dataclass
class CompressionResult:
    text: str
    kept: List[str] = field(default_factory=list)
    dropped: List[str] = field(default_factory=list)
    tokens: int = 0

    def as_dict(self) -> Dict[str, Any]:
        return {"text": self.text, "kept": self.kept, "dropped": self.dropped,
                "tokens": self.tokens}


def compress(blocks: Iterable[Block], *, budget_tokens: int = 2000,
             summary_prefix: str = "") -> CompressionResult:
    rows = list(blocks)
    if budget_tokens < 1:
        raise ValueError("budget_tokens must be >= 1")
    mandatory = [block for block in rows if block.must_keep]
    mandatory_tokens = sum(block.tokens for block in mandatory)
    if mandatory_tokens > budget_tokens:
        raise CompressionError(
            "must-keep blocks need %d tokens, budget is %d"
            % (mandatory_tokens, budget_tokens))
    optional = sorted((block for block in rows if not block.must_keep),
                      key=lambda block: (-block.relevance, block.id))
    selected = list(mandatory)
    used = mandatory_tokens
    dropped: List[str] = []
    for block in optional:
        if used + block.tokens > budget_tokens:
            dropped.append(block.id)
            continue
        selected.append(block)
        used += block.tokens
    ordered = sorted(selected, key=lambda block: (not block.must_keep,
                                                  -block.relevance, block.id))
    body = "\n\n".join("<!-- %s -->\n%s" % (block.id, block.text.strip())
                       for block in ordered)
    text = (summary_prefix.strip() + "\n\n" if summary_prefix else "") + body
    return CompressionResult(text=text,
                             kept=[block.id for block in ordered],
                             dropped=dropped, tokens=used)