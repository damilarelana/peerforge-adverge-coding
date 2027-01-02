#!/usr/bin/env python3
# adverge/native/trace_db.py — Part 365 §365.8.3
"""FFI wrapper for peerforge-trace. Policy, API and fallback stay in TraceDB."""
from __future__ import annotations

import ctypes
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import envelope, loader


def _bytes(value: str):
    """UTF-8 bytes as a stable ctypes buffer plus its true length."""
    raw = value.encode("utf-8")
    return (ctypes.c_ubyte * max(1, len(raw))).from_buffer_copy(raw or b"\x00"), len(raw)


class _NativeTrace:
    """One native handle. `available()` False means TraceDB must use sqlite3."""

    def __init__(self, db_path: Path | str) -> None:
        self._lib = loader.get("trace")
        self._handle: Optional[int] = None
        if self._lib is None:
            return
        u8 = ctypes.POINTER(ctypes.c_ubyte)
        self._lib.pf_trace_open.argtypes = [u8, ctypes.c_size_t]
        self._lib.pf_trace_open.restype = ctypes.c_int64
        self._lib.pf_trace_insert.argtypes = [
            ctypes.c_uint64, u8, ctypes.c_size_t, u8, ctypes.c_size_t,
            u8, ctypes.c_size_t, u8, ctypes.c_size_t]
        self._lib.pf_trace_insert.restype = ctypes.c_int64
        self._lib.pf_trace_insert_batch.argtypes = [
            ctypes.c_uint64, u8, ctypes.c_size_t, u8, ctypes.c_size_t]
        self._lib.pf_trace_insert_batch.restype = ctypes.c_int64
        self._lib.pf_trace_query.argtypes = [
            ctypes.c_uint64, u8, ctypes.c_size_t, ctypes.c_int64, u8, ctypes.c_size_t]
        self._lib.pf_trace_query.restype = envelope.PfBuf
        self._lib.pf_trace_count.argtypes = [ctypes.c_uint64, u8, ctypes.c_size_t]
        self._lib.pf_trace_count.restype = ctypes.c_int64
        self._lib.pf_trace_close.argtypes = [ctypes.c_uint64]
        path, length = _bytes(str(db_path))
        handle = int(self._lib.pf_trace_open(path, length))
        self._handle = handle if handle > 0 else None

    def available(self) -> bool:
        return self._lib is not None and self._handle is not None

    def insert(self, task_id: str, kind: str, ts: str, payload: str) -> int:
        task, tlen = _bytes(task_id)
        k, klen = _bytes(kind)
        stamp, slen = _bytes(ts)
        body, blen = _bytes(payload)
        return int(self._lib.pf_trace_insert(
            self._handle, task, tlen, k, klen, stamp, slen, body, blen))

    def insert_many(self, task_id: str, rows: List[tuple[str, str, str]]) -> int:
        raw = json.dumps(
            [{"kind": kind, "ts": ts, "payload": payload} for kind, ts, payload in rows],
            separators=(",", ":"),
        ).encode("utf-8")
        body = (ctypes.c_ubyte * max(1, len(raw))).from_buffer_copy(raw or b"\x00")
        task, tlen = _bytes(task_id)
        return int(self._lib.pf_trace_insert_batch(self._handle, task, tlen, body, len(raw)))

    def query(self, task_id: str, limit: int, kind: Optional[str]) -> Optional[List[Dict[str, Any]]]:
        task, tlen = _bytes(task_id)
        k, klen = _bytes(kind or "")
        buf = self._lib.pf_trace_query(self._handle, task, tlen, int(limit), k, klen)
        return envelope.read(self._lib, buf)

    def count(self, task_id: str) -> int:
        task, tlen = _bytes(task_id)
        return int(self._lib.pf_trace_count(self._handle, task, tlen))

    def close(self) -> None:
        if self._lib is not None and self._handle is not None:
            self._lib.pf_trace_close(self._handle)
        self._handle = None
