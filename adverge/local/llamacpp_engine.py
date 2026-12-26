"""llama.cpp engine descriptor (Part 215).

Describes how to invoke llama.cpp with declared parameters. A missing model path
is refused before any process is started.
"""
from __future__ import annotations

from typing import Any, Dict


def command(model_path: str, *, context: int = 4096, threads: int = 4,
            prompt: str = "") -> Dict[str, Any]:
    if not str(model_path).strip():
        return {"ok": False, "reason": "model path is required", "command": []}
    if context < 1 or threads < 1:
        raise ValueError("context and threads must be >= 1")
    rows = ["llama-cli", "-m", model_path, "-c", str(context), "-t", str(threads)]
    if prompt:
        rows += ["-p", prompt]
    return {"ok": True, "command": rows, "engine": "llama.cpp"}
