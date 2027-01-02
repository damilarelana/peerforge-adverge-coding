"""SSRF-guarded source fetch (Part 347).

The fetch boundary validates before it connects: scheme, host allowlist, private
address ranges, and a byte cap. There is no ambient network in this module — a
caller must inject ``fetch_impl``; the default refuses, so a test or an offline
build cannot accidentally reach the internet.
"""
from __future__ import annotations

import ipaddress
import socket
import urllib.parse
import urllib.request
from typing import Any, Callable, Dict, Iterable, Optional

ALLOWED_SCHEMES = ("http", "https")
MAX_BYTES = 5 * 1024 * 1024
PRIVATE_HOSTS = {"localhost", "localhost.localdomain", "0.0.0.0", "::1"}
PRIVATE_PREFIXES = ("127.", "10.", "192.168.", "169.254.", "172.16.",
                    "172.17.", "172.18.", "172.19.", "172.2", "172.3", "fc",
                    "fd", "fe80")


class FetchError(RuntimeError):
    """A URL failed validation, or the fetch failed."""


class FetchDisabled(FetchError):
    """No transport was injected; the module will not use the network by itself."""


def validate_url(url: str, *, allow_hosts: Optional[Iterable[str]] = None,
                 allow_private: bool = False) -> Dict[str, Any]:
    parsed = urllib.parse.urlsplit(str(url))
    if parsed.scheme not in ALLOWED_SCHEMES:
        raise FetchError("scheme not allowed: %r" % parsed.scheme)
    if not parsed.hostname:
        raise FetchError("URL has no host")
    host = parsed.hostname.lower()
    if allow_hosts is not None:
        allowed = {entry.lower() for entry in allow_hosts}
        if host not in allowed and not any(host.endswith("." + entry)
                                           for entry in allowed):
            raise FetchError("host not in allowlist: %s" % host)
    if not allow_private:
        if host in PRIVATE_HOSTS or host.startswith(PRIVATE_PREFIXES):
            raise FetchError("private address refused: %s" % host)
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and (address.is_private or address.is_loopback
                                    or address.is_link_local):
            raise FetchError("private address refused: %s" % host)
    if parsed.port is not None and parsed.port not in (80, 443):
        raise FetchError("port not allowed: %s" % parsed.port)
    return {"url": parsed.geturl(), "host": host, "scheme": parsed.scheme}


def fetch(url: str, *, fetch_impl: Optional[Callable[[str, int], bytes]] = None,
          allow_hosts: Optional[Iterable[str]] = None, allow_private: bool = False,
          max_bytes: int = MAX_BYTES, timeout: int = 15) -> Dict[str, Any]:
    meta = validate_url(url, allow_hosts=allow_hosts, allow_private=allow_private)
    if fetch_impl is None:
        raise FetchDisabled(
            "no fetch transport injected; pass fetch_impl to fetch %s" % url)
    try:
        raw = fetch_impl(meta["url"], timeout)
    except Exception as exc:
        raise FetchError("fetch failed: %s" % exc) from exc
    if not isinstance(raw, (bytes, bytearray)):
        raise FetchError("transport returned %s, expected bytes" % type(raw).__name__)
    if len(raw) > max_bytes:
        raise FetchError("response exceeds %d bytes" % max_bytes)
    return {"url": meta["url"], "host": meta["host"], "bytes": len(raw),
            "content": bytes(raw)}


class _GuardedRedirect(urllib.request.HTTPRedirectHandler):
    """Validate every redirect hop, not just the URL the caller passed.

    `urllib.request.urlopen` follows 30x automatically; without this handler a
    public URL can redirect to `http://127.0.0.1/` and the first-hop check never
    sees it (E215). The opener installs this handler, and each hop is validated
    with the same rules as the first request.
    """

    def __init__(self, allow_hosts: Optional[Iterable[str]] = None,
                 allow_private: bool = False):
        super().__init__()
        self._allow_hosts = allow_hosts
        self._allow_private = allow_private

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_url(newurl, allow_hosts=self._allow_hosts,
                     allow_private=self._allow_private)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def urllib_request(url: str, *, method: str = "GET",
                   headers: Optional[Dict[str, str]] = None,
                   data: Optional[bytes] = None, timeout: int = 15,
                   allow_hosts: Optional[Iterable[str]] = None,
                   allow_private: bool = False) -> bytes:
    """One guarded HTTP request (GET or POST), with every hop validated.

    This is the only place the build issues an outbound request. Callers that
    want the network must opt in explicitly; the retrieval connectors receive
    this function through an injected transport.
    """
    validate_url(url, allow_hosts=allow_hosts, allow_private=allow_private)
    request = urllib.request.Request(
        url, data=data if method.upper() != "GET" else None,
        headers=dict(headers or {"User-Agent": "peerforge/9.10"}),
        method=method.upper())
    opener = urllib.request.build_opener(
        _GuardedRedirect(allow_hosts, allow_private))
    with opener.open(request, timeout=timeout) as response:
        payload = response.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES:
        raise FetchError("response exceeds %d bytes" % MAX_BYTES)
    return payload


def urllib_fetch(url: str, timeout: int = 15,
                 allow_hosts: Optional[Iterable[str]] = None,
                 allow_private: bool = False) -> bytes:
    """Explicit opt-in transport for callers that really want the network.

    Every redirect hop is validated before it is followed. `allow_hosts` and
    `allow_private` are passed through so a caller cannot widen the first hop
    and silently widen the rest.
    """
    return urllib_request(url, timeout=timeout, allow_hosts=allow_hosts,
                          allow_private=allow_private)