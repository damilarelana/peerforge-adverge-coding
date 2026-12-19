"""Web admission (Part 60, Part 281).

Decides whether a fetched page may enter the corpus: the URL scheme must be
http(s), the host must not be private, and the body must be non-empty text. A
refusal names the rule.
"""
from __future__ import annotations

import ipaddress
from typing import Any, Dict
from urllib.parse import urlparse


def admit(url: str, body: str, *, max_bytes: int = 5_000_000) -> Dict[str, Any]:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return {"admitted": False, "reason": "unsupported scheme"}
    host = (parsed.hostname or "").lower()
    if not host:
        return {"admitted": False, "reason": "missing host"}
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and (address.is_private or address.is_loopback):
        return {"admitted": False, "reason": "private address"}
    if not (body or "").strip():
        return {"admitted": False, "reason": "empty body"}
    if len((body or "").encode()) > max_bytes:
        return {"admitted": False, "reason": "body exceeds %d bytes" % max_bytes}
    return {"admitted": True, "reason": "", "host": host}
