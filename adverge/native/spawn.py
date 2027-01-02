#!/usr/bin/env python3
# adverge/native/spawn.py — PART 366 §366.2
"""Supervised subprocess run: process group, deadline, captured output, or None."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from . import envelope, loader


def run(argv: Sequence[str], *, cwd: Optional[str] = None,
        env: Optional[Dict[str, str]] = None, timeout_ms: int = 120_000,
        attempts: int = 2) -> Optional[Dict[str, Any]]:
    lib = loader.get("spawn")
    if lib is None or not argv:
        return None
    lib.pf_spawn_run.restype = envelope.PfBuf
    request: Dict[str, Any] = {
        "argv": [str(part) for part in argv],
        "timeout_ms": int(timeout_ms),
        "attempts": int(attempts),
    }
    if cwd:
        request["cwd"] = str(cwd)
    if env is not None:
        request["env"] = [[str(k), str(v)] for k, v in env.items()]
    payload, length = envelope.to_input(lib, request)
    out = envelope.read(lib, lib.pf_spawn_run(payload, length))
    return out or None
