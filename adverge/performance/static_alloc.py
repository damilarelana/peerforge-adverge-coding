"""Pre-allocated buffers (Part 216).

Allocation in a hot path is a latency decision. These classes allocate once,
reuse, and refuse to grow: a request for more capacity is an error the caller
must handle, not a silent realloc.
"""
from __future__ import annotations

import threading
from typing import Any, Dict, List, Optional


class BufferFull(RuntimeError):
    """A write would exceed the fixed capacity."""


class StaticBuffer:
    def __init__(self, capacity: int):
        if capacity < 1:
            raise ValueError("capacity must be >= 1")
        self.capacity = int(capacity)
        self._array = bytearray(capacity)
        self._size = 0
        self._writes = 0

    def write(self, data: bytes) -> int:
        payload = bytes(data)
        if self._size + len(payload) > self.capacity:
            raise BufferFull("write of %d exceeds %d free bytes"
                             % (len(payload), self.capacity - self._size))
        self._array[self._size:self._size + len(payload)] = payload
        self._size += len(payload)
        self._writes += 1
        return self._size

    def read(self) -> bytes:
        return bytes(self._array[:self._size])

    def reset(self) -> None:
        self._size = 0

    @property
    def free(self) -> int:
        return self.capacity - self._size

    def stats(self) -> Dict[str, int]:
        return {"capacity": self.capacity, "size": self._size,
                "free": self.free, "writes": self._writes}


class ArrayPool:
    """Fixed number of fixed-size buffers, acquired and released by callers."""

    def __init__(self, slot_size: int = 4096, count: int = 4):
        if slot_size < 1 or count < 1:
            raise ValueError("slot_size and count must be positive")
        self.slot_size = int(slot_size)
        self._free: List[bytearray] = [bytearray(slot_size) for _ in range(count)]
        self._lock = threading.Lock()
        self._in_use = 0
        self._exhausted = 0

    def acquire(self) -> Optional[bytearray]:
        with self._lock:
            if not self._free:
                self._exhausted += 1
                return None
            self._in_use += 1
            return self._free.pop()

    def release(self, buffer: bytearray) -> bool:
        if len(buffer) != self.slot_size:
            raise ValueError("foreign buffer released")
        with self._lock:
            buffer[:] = b"\x00" * self.slot_size
            self._free.append(buffer)
            self._in_use = max(0, self._in_use - 1)
            return True

    def stats(self) -> Dict[str, int]:
        with self._lock:
            return {"slot_size": self.slot_size, "free": len(self._free),
                    "in_use": self._in_use, "exhausted": self._exhausted}