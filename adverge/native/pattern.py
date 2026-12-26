#!/usr/bin/env python3
# adverge/native/pattern.py — Part 365 §365.8.4
"""Row-ranking binding. The Python twin `analyse(rows, minimum)` stays authoritative."""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping, Optional

from . import envelope, loader


def analyse(rows: Iterable[Mapping[str, Any]], *, minimum: int = 2) -> Optional[Dict[str, Any]]:
    lib = loader.get("pattern")
    if lib is None:
        return None
    lib.pf_pattern_analyse.restype = envelope.PfBuf
    payload, length = envelope.to_input(
        lib, {"rows": [dict(row) for row in rows], "minimum": int(minimum)}
    )
    return envelope.read(lib, lib.pf_pattern_analyse(payload, length))
