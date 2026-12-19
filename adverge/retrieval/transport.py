"""Injected HTTP transport for research connectors (Part 361).

The connectors never import `urllib`; they receive a callable with this shape.
This module is that callable, and it is the only opt-in bridge to the guarded
fetch in `adverge.knowledge.source_fetch`, which validates the scheme, host,
private ranges, port, every redirect hop, and the byte cap.

It is constructed by the service only when `retrieval.network.enabled` is true;
the default configuration is offline.
"""
from __future__ import annotations

from typing import Dict

from adverge.knowledge.source_fetch import urllib_request


def http_request(url: str, method: str, headers: Dict[str, str], body: bytes,
                 timeout: float) -> bytes:
    """Perform one guarded request and return the raw bytes."""
    return urllib_request(
        url, method=method or "GET", headers=headers, data=body,
        timeout=int(timeout) if timeout else 15)


__all__ = ["http_request"]
