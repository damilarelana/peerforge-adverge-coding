"""Repository hygiene (Part 63, Part 33).

Finds build residue and accidental artifacts: caches, temporary files, empty
files, and very large files. Findings are listed with a reason; the scan does not
delete anything.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

CACHE_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}
TEMP_SUFFIXES = {".tmp", ".orig", ".rej", ".swp", ".bak"}
MAX_BYTES = 5 * 1024 * 1024


def scan(root: Path | str, *, max_bytes: int = MAX_BYTES) -> Dict[str, Any]:
    base = Path(root)
    if not base.is_dir():
        raise FileNotFoundError(str(base))
    findings: List[Dict[str, Any]] = []
    files = 0
    for path in sorted(base.rglob("*")):
        if path.is_dir():
            if path.name in CACHE_DIRS:
                findings.append({"path": str(path.relative_to(base)),
                                 "problem": "cache directory"})
            continue
        files += 1
        if path.suffix in TEMP_SUFFIXES:
            findings.append({"path": str(path.relative_to(base)),
                             "problem": "temporary file"})
        elif path.stat().st_size == 0:
            findings.append({"path": str(path.relative_to(base)),
                             "problem": "empty file"})
        elif path.stat().st_size > max_bytes:
            findings.append({"path": str(path.relative_to(base)),
                            "problem": "larger than %d bytes" % max_bytes})
    return {"files": files, "findings": findings, "ok": not findings}
