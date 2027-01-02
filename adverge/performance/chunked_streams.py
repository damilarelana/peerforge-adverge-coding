"""Chunked streams (Part 119, Part 131).

Large payloads are moved in bounded chunks with an explicit index, so a
consumer can checkpoint. A chunk never exceeds the limit, and the final chunk
is marked so a reader does not need to guess when a stream ended.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, Iterator, List, Optional, Sequence

DEFAULT_CHUNK = 32 * 1024


@dataclass(frozen=True)
class Chunk:
    index: int
    data: bytes
    final: bool

    @property
    def size(self) -> int:
        return len(self.data)

    def as_dict(self) -> Dict[str, Any]:
        return {"index": self.index, "size": self.size, "final": self.final}


def _as_bytes(payload: Any) -> bytes:
    if isinstance(payload, bytes):
        return payload
    if isinstance(payload, bytearray):
        return bytes(payload)
    if isinstance(payload, str):
        return payload.encode("utf-8")
    raise TypeError("chunk source must be bytes, bytearray, or str")


def chunks(payload: Any, *, size: int = DEFAULT_CHUNK) -> Iterator[Chunk]:
    data = _as_bytes(payload)
    if size < 1:
        raise ValueError("size must be >= 1")
    if not data:
        yield Chunk(0, b"", True)
        return
    index = 0
    for start in range(0, len(data), size):
        block = data[start:start + size]
        index += 1
        yield Chunk(index, block, start + size >= len(data))


def collect(stream: Iterable[Chunk]) -> bytes:
    """Reassemble a stream and refuse a gap or a duplicate index."""
    expected = 1
    parts: List[bytes] = []
    for chunk in stream:
        if chunk.index != expected:
            raise ValueError("chunk %d arrived, expected %d"
                             % (chunk.index, expected))
        parts.append(chunk.data)
        expected += 1
    return b"".join(parts)


def split(payload: Any, *, size: int = DEFAULT_CHUNK) -> List[bytes]:
    return [chunk.data for chunk in chunks(payload, size=size)]


def metadata(stream: Iterable[Chunk]) -> Dict[str, Any]:
    rows = list(stream)
    return {"count": len(rows),
            "bytes": sum(row.size for row in rows),
            "final_seen": bool(rows) and rows[-1].final,
            "largest": max((row.size for row in rows), default=0)}
