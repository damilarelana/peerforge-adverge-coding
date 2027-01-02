"""Persistent store manager (Part 73, Part 72).

Opens named stores under a root and refuses a name that escapes it. A store that
cannot be opened is an error; the manager never returns an empty store as a
fallback.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict


class StoreManager:
    def __init__(self, root: Path | str = "ledger/persistent"):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, name: str) -> Path:
        if not name.strip():
            raise ValueError("store name is required")
        target = (self.root / name).resolve()
        if self.root not in target.parents and target != self.root:
            raise ValueError("store escapes the root: %s" % name)
        return target

    def write(self, name: str, text: str) -> Dict[str, Any]:
        target = self.path_for(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return {"store": name, "path": str(target), "bytes": len(text.encode())}

    def read(self, name: str) -> str:
        target = self.path_for(name)
        if not target.is_file():
            raise FileNotFoundError(str(target))
        return target.read_text(encoding="utf-8")
