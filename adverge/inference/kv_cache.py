"""KV cache sizing (Part 215).

Sizes a KV cache from layers, heads, head dimension, tokens, and bytes per
element. A zero or negative dimension is refused; the result is labelled derived.
"""
from __future__ import annotations

from typing import Any, Dict


def size_bytes(*, layers: int, heads: int, head_dim: int, tokens: int,
               bytes_per_element: int = 2) -> Dict[str, Any]:
    for name, value in (("layers", layers), ("heads", heads),
                        ("head_dim", head_dim), ("tokens", tokens),
                        ("bytes_per_element", bytes_per_element)):
        if value <= 0:
            raise ValueError("%s must be positive" % name)
    total = layers * heads * head_dim * tokens * bytes_per_element * 2
    return {"bytes": total, "mb": round(total / 1_000_000, 3),
            "provenance": "derived"}
