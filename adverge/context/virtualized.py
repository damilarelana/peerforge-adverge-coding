"""Virtualised context assembly (Parts 321, 330).

The packer fills a token budget by relevance, keeps provenance for every block,
and reports exactly what it dropped. A silent truncation is the failure mode
this module exists to prevent.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Iterable, List


def estimate_tokens(text: str) -> int:
    """Cheap, deterministic estimate (4 characters per token)."""
    return max(1, len(text) // 4)


@dataclass
class Block:
    source: str
    text: str
    relevance: float = 0.5
    kind: str = "context"

    @property
    def tokens(self) -> int:
        return estimate_tokens(self.text)


@dataclass
class PackedContext:
    text: str
    used_tokens: int
    included: List[str] = field(default_factory=list)
    dropped: List[str] = field(default_factory=list)

    def as_dict(self) -> Dict[str, object]:
        return {"used_tokens": self.used_tokens, "included": self.included,
                "dropped": self.dropped, "text": self.text}


class ContextPacker:
    def __init__(self, budget_tokens: int = 4096):
        if budget_tokens <= 0:
            raise ValueError("budget must be positive")
        self.budget = int(budget_tokens)

    def pack(self, blocks: Iterable[Block]) -> PackedContext:
        ordered = sorted(blocks, key=lambda block: (-block.relevance,
                                                    block.source))
        used = 0
        included: List[Block] = []
        dropped: List[str] = []
        for block in ordered:
            if used + block.tokens > self.budget:
                dropped.append(block.source)
                continue
            included.append(block)
            used += block.tokens
        body = "\n\n".join(
            "<!-- %s (%s, relevance %.2f) -->\n%s"
            % (block.source, block.kind, block.relevance, block.text.strip())
            for block in included)
        return PackedContext(text=body, used_tokens=used,
                             included=[block.source for block in included],
                             dropped=dropped)