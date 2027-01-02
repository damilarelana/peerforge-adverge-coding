"""Codebase analysis (Part 12.28).

Reports file and line counts by suffix and the largest files. An empty tree is
reported as empty, not as a successful analysis.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

SKIP = {"__pycache__", ".git", "node_modules", ".venv"}


def analyze(root: Path | str, *, top: int = 5) -> Dict[str, Any]:
    base = Path(root)
    if not base.is_dir():
        raise FileNotFoundError(str(base))
    if top < 1:
        raise ValueError("top must be >= 1")
    by_suffix: Dict[str, int] = {}
    largest = []
    files = 0
    for path in base.rglob("*"):
        if any(part in SKIP for part in path.parts) or not path.is_file():
            continue
        files += 1
        suffix = path.suffix or "(none)"
        lines = len(path.read_text(encoding="utf-8", errors="ignore").splitlines())
        by_suffix[suffix] = by_suffix.get(suffix, 0) + lines
        largest.append({"path": str(path.relative_to(base)), "lines": lines})
    largest.sort(key=lambda row: (-row["lines"], row["path"]))
    return {"files": files, "by_suffix": dict(sorted(by_suffix.items())),
            "largest": largest[:top], "empty": files == 0}
