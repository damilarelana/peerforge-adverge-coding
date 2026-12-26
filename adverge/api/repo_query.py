"""Repository query API (Part 321).

Read-only, bounded, and contained. Every path is resolved under the repository
root; every query has a LIMIT; a binary or oversized file is reported as
unreadable rather than decoded into noise.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from adverge.security.host_enforcement import resolve_within

MAX_LIMIT = 200
MAX_FILE_BYTES = 512 * 1024


class RepoQuery:
    def __init__(self, root: Path | str = ".", *, suffixes: Optional[tuple] = None):
        self.root = Path(root).resolve()
        self.suffixes = suffixes or (".py", ".md", ".yaml", ".yml", ".json", ".jsonl", ".txt")

    def _resolve(self, path: Path | str) -> Path:
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = self.root / candidate
        return resolve_within(candidate, [self.root])

    def _limit(self, limit: int) -> int:
        return max(1, min(int(limit), MAX_LIMIT))

    def list_files(self, *, suffix: str = "", limit: int = 100) -> List[str]:
        cap = self._limit(limit)
        files = []
        for path in sorted(self.root.rglob("*")):
            if not path.is_file():
                continue
            if suffix and path.suffix != suffix:
                continue
            if not suffix and path.suffix not in self.suffixes:
                continue
            files.append(str(path.relative_to(self.root)))
            if len(files) >= cap:
                break
        return files

    def read(self, path: Path | str, *, max_bytes: int = MAX_FILE_BYTES) -> Dict[str, Any]:
        target = self._resolve(path)
        try:
            raw = target.read_bytes()
        except OSError as exc:
            return {"path": str(target), "outcome": "UNREADABLE",
                    "error": type(exc).__name__, "text": ""}
        if len(raw) > max_bytes:
            raw = raw[:max_bytes]
            outcome = "PARTIAL"
        else:
            outcome = "SUCCESS_WITH_DATA" if raw else "SUCCESS_EMPTY"
        if b"\x00" in raw[:1024]:
            return {"path": str(target), "outcome": "UNREADABLE",
                    "error": "binary", "text": ""}
        return {"path": str(target), "outcome": outcome,
                "text": raw.decode("utf-8", errors="replace"),
                "bytes": len(raw)}

    def find_symbol(self, name: str, *, limit: int = 20) -> List[Dict[str, Any]]:
        if not str(name).strip():
            raise ValueError("symbol name is required")
        pattern = re.compile(r"^\s*(?:def|class)\s+%s\b" % re.escape(str(name)),
                             re.MULTILINE)
        return self._search(pattern, limit=limit, suffix=".py")

    def grep(self, pattern: str, *, limit: int = 50,
             suffix: str = "") -> List[Dict[str, Any]]:
        if not str(pattern).strip():
            raise ValueError("pattern is required")
        try:
            compiled = re.compile(str(pattern))
        except re.error as exc:
            raise ValueError("invalid pattern: %s" % exc) from exc
        return self._search(compiled, limit=limit, suffix=suffix)

    def _search(self, pattern: re.Pattern, *, limit: int,
                suffix: str = "") -> List[Dict[str, Any]]:
        cap = self._limit(limit)
        matches: List[Dict[str, Any]] = []
        for relative in self.list_files(suffix=suffix or ".py", limit=MAX_LIMIT):
            try:
                text = (self.root / relative).read_text(encoding="utf-8",
                                                        errors="replace")
            except OSError:
                continue
            for number, line in enumerate(text.splitlines(), start=1):
                if pattern.search(line):
                    matches.append({"path": relative, "line": number,
                                    "text": line.strip()[:200]})
                    if len(matches) >= cap:
                        return matches
        return matches

    def tree(self, *, limit: int = 200) -> Dict[str, Any]:
        files = self.list_files(limit=limit)
        return {"root": str(self.root), "files": files, "count": len(files),
                "truncated": len(files) >= self._limit(limit)}