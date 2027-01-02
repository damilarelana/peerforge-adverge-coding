"""Discovery source registry (Part 60, Part 347).

Discovery sources are declared with a scheme and a trust level. A source with
an unknown scheme, a private host, or no declared trust is refused; the service
does not crawl an address it was not told about.
"""
from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

ALLOWED_SCHEMES = ("https", "http")
TRUST = ("primary", "secondary", "untrusted")
HOST = re.compile(r"^[a-z0-9.-]+$")


@dataclass(frozen=True)
class Source:
    id: str
    url: str
    trust: str = "secondary"
    tags: tuple = ()

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("source id is required")
        if self.trust not in TRUST:
            raise ValueError("unknown trust level: %s" % self.trust)
        parsed = urlparse(self.url)
        if parsed.scheme not in ALLOWED_SCHEMES:
            raise ValueError("unsupported scheme: %s" % parsed.scheme)
        host = (parsed.hostname or "").lower()
        if not HOST.match(host):
            raise ValueError("invalid host: %r" % host)
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and (address.is_private or address.is_loopback
                                    or address.is_link_local):
            raise ValueError("private address refused: %s" % host)

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "url": self.url, "trust": self.trust,
                "tags": list(self.tags)}


class Registry:
    def __init__(self) -> None:
        self._sources: Dict[str, Source] = {}

    def add(self, source: Source) -> Source:
        if source.id in self._sources:
            raise ValueError("source already registered: %s" % source.id)
        self._sources[source.id] = source
        return source

    def list(self, *, trust: Optional[str] = None) -> List[Dict[str, Any]]:
        rows = [source.as_dict() for source in self._sources.values()
                if trust is None or source.trust == trust]
        return sorted(rows, key=lambda row: row["id"])

    def enabled_for(self, tag: str) -> List[Dict[str, Any]]:
        return [source.as_dict() for source in self._sources.values()
                if tag in source.tags and source.trust != "untrusted"]
