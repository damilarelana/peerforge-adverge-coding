#!/usr/bin/env python3
# adverge/native/stream.py — PART 366 §366.2
"""Event-log tail binding: read complete lines from a byte offset, or None.

The Python generator keeps the frame format (`data: %s\n\n`), the `seq` counter and
the heartbeat; this only replaces the file read, the line split and the parse.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from . import envelope, loader


def tail(path: str, offset: int = 0, max_events: int = 512) -> Optional[Dict[str, Any]]:
    lib = loader.get("stream")
    if lib is None:
        return None
    lib.pf_stream_tail.restype = envelope.PfBuf
    payload, length = envelope.to_input(
        lib, {"path": str(path), "offset": int(offset), "max_events": int(max_events)})
    out = envelope.read(lib, lib.pf_stream_tail(payload, length))
    if not out:
        return None
    return {"events": out.get("events") or [],
            "next_offset": int(out.get("next_offset") or 0),
            "restarted": bool(out.get("restarted"))}
