"""Canonical serialisation and hashing (Parts 206, 262).

One canonical form for every signed or hashed payload: sorted keys, no
whitespace, UTF-8. Two processes that serialise the same data must produce the
same bytes, or a signature check becomes a serialisation test.
"""
from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any


def canonical_json(value: Any) -> str:
    """Deterministic JSON: sorted keys, tight separators, non-ASCII preserved."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def canonical_bytes(value: Any) -> bytes:
    return canonical_json(value).encode("utf-8")


def sha256_hex(value: Any) -> str:
    """SHA-256 over canonical bytes (or raw bytes/str when given)."""
    if isinstance(value, bytes):
        data = value
    elif isinstance(value, str):
        data = value.encode("utf-8")
    else:
        data = canonical_bytes(value)
    return hashlib.sha256(data).hexdigest()


def constant_time_equal(left: str, right: str) -> bool:
    """Timing-safe comparison for tokens and MACs."""
    return hmac.compare_digest(str(left).encode("utf-8"),
                               str(right).encode("utf-8"))


def hmac_hex(secret: bytes, message: str | bytes, *, algorithm: str = "sha256") -> str:
    data = message.encode("utf-8") if isinstance(message, str) else message
    return hmac.new(secret, data, getattr(hashlib, algorithm)).hexdigest()