"""Buffered I/O helpers (Part 119).

Reads are chunked and bounded. Writes are line-oriented and flushed in
batches, so a batch is one system call rather than one per line.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterator, List, Union

DEFAULT_CHUNK = 64 * 1024
PathLike = Union[Path, str]


def read_chunks(path: PathLike, *, chunk_size: int = DEFAULT_CHUNK) -> Iterator[bytes]:
    """Yield file bytes in fixed-size chunks."""
    if chunk_size < 1:
        raise ValueError("chunk_size must be >= 1")
    with Path(path).open("rb") as handle:
        while True:
            block = handle.read(chunk_size)
            if not block:
                return
            yield block


def read_text(path: PathLike, *, max_bytes: int = DEFAULT_CHUNK) -> Dict[str, object]:
    """Read at most ``max_bytes`` of text and report whether it was cut short."""
    if max_bytes < 1:
        raise ValueError("max_bytes must be >= 1")
    target = Path(path)
    size = target.stat().st_size
    with target.open("rb") as handle:
        raw = handle.read(max_bytes)
    return {
        "path": str(target),
        "bytes": len(raw),
        "size": size,
        "truncated": size > len(raw),
        "text": raw.decode("utf-8", errors="replace"),
    }


class LineWriter:
    """Append lines to a file, flushing every ``flush_every`` lines."""

    def __init__(self, path: PathLike, *, flush_every: int = 64):
        if flush_every < 1:
            raise ValueError("flush_every must be >= 1")
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.flush_every = int(flush_every)
        self._buffer: List[str] = []
        self.written = 0
        self.flushes = 0

    def write(self, line: str) -> None:
        self._buffer.append(line.rstrip("\n") + "\n")
        if len(self._buffer) >= self.flush_every:
            self.flush()

    def flush(self) -> int:
        if not self._buffer:
            return 0
        count = len(self._buffer)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.writelines(self._buffer)
            handle.flush()
        self._buffer.clear()
        self.written += count
        self.flushes += 1
        return count


def tail_lines(path: PathLike, limit: int = 20) -> List[str]:
    """Return the last ``limit`` non-empty lines, or [] when the file is absent."""
    if limit < 1:
        raise ValueError("limit must be >= 1")
    target = Path(path)
    if not target.exists():
        return []
    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    return [line for line in lines if line][-limit:]
