#!/usr/bin/env python3
# adverge/native/envelope.py — Part 365 §365.8.1
"""PfBuf <-> dict. Every native buffer is freed here and nowhere else (ABI-3)."""
from __future__ import annotations

import ctypes
import json
import logging
from typing import Any, Dict, Optional


logger = logging.getLogger("adverge.native")


class PfBuf(ctypes.Structure):
    _fields_ = [("ptr", ctypes.POINTER(ctypes.c_ubyte)),
                ("len", ctypes.c_size_t),
                ("cap", ctypes.c_size_t)]


class NativeError(RuntimeError):
    """Raised only when the *contract* is violated (ML_SHA_MISMATCH; ML_BOUNDED is reserved).

    Ordinary unavailability is NOT an error: it is a fallback (ABI-2).
    """

    def __init__(self, code: str, reason: str):
        super().__init__("%s: %s" % (code, reason))
        self.code = code
        self.reason = reason


def to_input(lib, payload) -> tuple:
    """Encode a JSON-serialisable payload for a native call.

    Returns (ctypes_buffer, length). The buffer must stay referenced for the
    whole call: ctypes does not keep it alive by itself.
    """
    blob = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return (ctypes.c_ubyte * max(1, len(blob))).from_buffer_copy(blob or b"\x00"), len(blob)


def to_text(lib, text: str) -> tuple:
    """Encode a *raw* UTF-8 payload.

    `canon_extract` takes the draft itself, not a JSON request: it decodes the
    buffer straight into the scanner so a 2 MB draft is not escaped twice. Every
    other boundary takes `to_input`'s JSON.
    """
    blob = str(text).encode("utf-8")
    buffer = ctypes.create_string_buffer(blob, len(blob))
    return buffer, ctypes.c_size_t(len(blob))


def read(lib, buf: PfBuf, *, raise_on_contract: bool = True) -> Optional[Dict[str, Any]]:
    """Free the buffer and return the envelope's `data`, or None on unavailability.

    ML_SHA_MISMATCH is a contract violation the caller must see. ML_BOUNDED is
    reserved and emitted by no v9.10 crate. ML_NATIVE_UNAVAILABLE / ML_ABI_MISMATCH /
    ML_BAD_HANDLE / ML_PARSE / ML_DB / ML_INTERNAL are fallbacks and return None.
    """
    try:
        if not buf.ptr or buf.len == 0:
            return None
        raw = ctypes.string_at(buf.ptr, buf.len)
    finally:
        lib.peerforge_free_buf(buf)          # ABI-3: freed in the same scope, always
    try:
        envelope = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    if envelope.get("ok") is True:
        return envelope.get("data")
    code = envelope.get("code", "ML_INTERNAL")
    if raise_on_contract and code in ("ML_BOUNDED", "ML_SHA_MISMATCH"):
        raise NativeError(code, envelope.get("reason", ""))
    logger.warning("event=native_fallback code=%s reason=%s",
                   code, envelope.get("reason", ""))
    return None
