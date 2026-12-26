#!/usr/bin/env python3
# adverge/native/embed.py — PART 366 §366.2
"""Embedding binding. `BlindSpotAtlas._embed` stays the authority on shape."""
from __future__ import annotations

from typing import List, Optional

from . import envelope, loader


def embed_text(text: str) -> Optional[List[float]]:
    """One vector for one text; `None` when the crate is absent or refuses."""
    lib = loader.get("embed")
    if lib is None:
        return None
    lib.pf_embed_text.restype = envelope.PfBuf
    payload, length = envelope.to_input(lib, {"texts": [str(text)]})
    out = envelope.read(lib, lib.pf_embed_text(payload, length))
    if not out:
        return None
    vectors = out.get("vectors") or []
    return list(vectors[0]) if vectors else None
