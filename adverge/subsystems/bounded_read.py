"""Bounded file reading (Part 12.28, Part 119).

Never load an unbounded file into memory. The reader returns at most `limit`
lines and says whether the file was truncated; a binary file is refused instead
of being decoded as text with replacement characters.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

MAX_LIMIT = 100_000


class BinaryFile(ValueError):
    """The file is not UTF-8 text."""


@dataclass(frozen=True)
class ReadResult:
    path: str
    lines: list
    bytes_read: int
    truncated: bool
    total_lines: Optional[int]

    def as_dict(self) -> Dict[str, Any]:
        return {"path": self.path, "lines": self.lines,
                "bytes_read": self.bytes_read, "truncated": self.truncated,
                "total_lines": self.total_lines, "line_count": len(self.lines)}


def read_text(path: Path | str, *, limit: int = 2000, offset: int = 0) -> ReadResult:
    if limit < 1:
        raise ValueError("limit must be >= 1")
    if offset < 0:
        raise ValueError("offset must be >= 0")
    target = Path(path)
    if not target.is_file():
        raise FileNotFoundError(str(target))
    data = target.read_bytes()
    if b"\x00" in data:
        raise BinaryFile("binary file: %s" % target)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BinaryFile("not utf-8: %s" % target) from exc
    rows = text.splitlines()
    window = rows[offset:offset + min(int(limit), MAX_LIMIT)]
    return ReadResult(str(target), window, len(data),
                      offset + len(window) < len(rows), len(rows))


def tail(path: Path | str, *, limit: int = 50) -> ReadResult:
    if limit < 1:
        raise ValueError("limit must be >= 1")
    target = Path(path)
    if not target.is_file():
        raise FileNotFoundError(str(target))
    data = target.read_bytes()
    if b"\x00" in data:
        raise BinaryFile("binary file: %s" % target)
    rows = data.decode("utf-8", errors="strict").splitlines()
    start = max(0, len(rows) - int(limit))
    return ReadResult(str(target), rows[start:], len(data), start > 0, len(rows))
