"""Task sandbox (Part 33, Part 123).

Confines a task to a workspace directory and refuses an escape. The sandbox
returns the resolved path; it never silently widens.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict


class Sandbox:
    def __init__(self, root: Path | str) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def resolve(self, relative: str) -> Dict[str, Any]:
        target = (self.root / relative).resolve()
        if self.root not in target.parents and target != self.root:
            return {"ok": False, "reason": "path escapes the sandbox"}
        return {"ok": True, "path": str(target)}

    def write(self, relative: str, text: str) -> Dict[str, Any]:
        resolved = self.resolve(relative)
        if not resolved["ok"]:
            return resolved
        Path(resolved["path"]).parent.mkdir(parents=True, exist_ok=True)
        Path(resolved["path"]).write_text(text, encoding="utf-8")
        return {"ok": True, "bytes": len(text.encode())}
