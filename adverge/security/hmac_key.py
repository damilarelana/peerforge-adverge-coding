"""HMAC signing (Part 281, Part 283).

Signs and verifies payloads with HMAC-SHA256 and compares in constant time. An
empty key is refused; a signature without a key is never accepted.
"""
from __future__ import annotations

import hashlib
import hmac
from typing import Any, Dict


def sign(payload: bytes, *, key: str) -> str:
    if not key:
        raise ValueError("a signing key is required")
    return hmac.new(key.encode(), payload, hashlib.sha256).hexdigest()


def verify(payload: bytes, signature: str, *, key: str) -> Dict[str, Any]:
    if not key:
        raise ValueError("a signing key is required")
    expected = sign(payload, key=key)
    return {"valid": hmac.compare_digest(expected, str(signature)),
            "algorithm": "hmac-sha256"}
