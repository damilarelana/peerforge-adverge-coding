#!/usr/bin/env python3
# adverge/native/canon.py — PART 366 §366.2
"""Fence scan binding. `canonicalize._fenced_blocks` stays the authority on selection."""
from __future__ import annotations

from typing import List, Optional, Tuple

from . import envelope, loader

# Below this many bytes the FFI round-trip costs more than the Python walk it
# replaces. Measured on this host, same input both ways:
#
#     34-byte draft    native  9.5 us    python  1.7 us    (native 5.6x slower)
#     90 KB draft      native  0.2 ms    python  1.0 ms    (native 6.0x faster)
#
# The crossover sits near 16 KB, so the gate is twice that: small drafts stay in
# Python, large ones go native. A caller below the gate gets None and its existing
# fallback runs — the same contract it already had for a missing library.
MIN_NATIVE_BYTES = 32_768


def fenced_blocks(text: str) -> Optional[List[Tuple[str, str]]]:
    """Every fenced block as `(info, body)`, in document order."""
    if len(text.encode("utf-8", "ignore")) < MIN_NATIVE_BYTES:
        return None
    lib = loader.get("canon")
    if lib is None:
        return None
    lib.canon_extract.restype = envelope.PfBuf
    payload, length = envelope.to_text(lib, text)
    out = envelope.read(lib, lib.canon_extract(payload, length))
    if out is None:
        return None
    return [(block["info"], block["body"]) for block in out["blocks"]]


def scan(text: str) -> Optional[dict]:
    """The full scan: `selected`, `bare_candidates`, `blocks`, `unterminated`."""
    if len(text.encode("utf-8", "ignore")) < MIN_NATIVE_BYTES:
        return None
    lib = loader.get("canon")
    if lib is None:
        return None
    lib.canon_extract.restype = envelope.PfBuf
    payload, length = envelope.to_text(lib, text)
    return envelope.read(lib, lib.canon_extract(payload, length))
