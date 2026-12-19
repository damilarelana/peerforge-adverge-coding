"""Agent identity and capability tokens (Part 261, INV-3xxx security).

A token binds an agent to a scope set, a task, and an expiry. It is an HMAC over
the canonical claims, so a verifier that shares the secret can check it without
a database. Expired, malformed, or scope-mismatched tokens fail closed.
"""
from __future__ import annotations

import base64
import time
from dataclasses import dataclass
from typing import Any, Dict, Iterable, Optional

from adverge.security.canonical import canonical_json, constant_time_equal, hmac_hex

VERSION = "v1"


class IAMError(PermissionError):
    """A token is absent, malformed, expired, or lacks the required scope."""


@dataclass(frozen=True)
class Token:
    agent_id: str
    scopes: tuple[str, ...]
    task_id: str
    issued_at: int
    expires_at: int

    def has(self, scope: str) -> bool:
        return scope in self.scopes or "*" in self.scopes


class AgentIAM:
    def __init__(self, secret: bytes, *, clock=time.time):
        if not secret:
            raise ValueError("AgentIAM requires a non-empty secret")
        self._secret = secret
        self._clock = clock

    def issue(self, agent_id: str, scopes: Iterable[str], *, task_id: str = "",
              ttl_seconds: int = 900, now: Optional[int] = None) -> str:
        if not agent_id:
            raise IAMError("agent_id is required")
        scopes = tuple(sorted({str(scope) for scope in scopes if str(scope)}))
        if not scopes:
            raise IAMError("at least one scope is required")
        issued = int(now if now is not None else self._clock())
        claims = {"agent_id": agent_id, "scopes": list(scopes),
                  "task_id": str(task_id), "iat": issued,
                  "exp": issued + max(1, int(ttl_seconds))}
        body = base64.urlsafe_b64encode(canonical_json(claims).encode()).decode()
        signature = hmac_hex(self._secret, "%s.%s" % (VERSION, body))
        return "%s.%s.%s" % (VERSION, body, signature)

    def verify(self, token: str, *, scope: Optional[str] = None,
               task_id: Optional[str] = None,
               now: Optional[int] = None) -> Token:
        parts = str(token or "").split(".")
        if len(parts) != 3 or parts[0] != VERSION:
            raise IAMError("malformed token")
        version, body, signature = parts
        expected = hmac_hex(self._secret, "%s.%s" % (version, body))
        if not constant_time_equal(signature, expected):
            raise IAMError("bad signature")
        try:
            claims: Dict[str, Any] = __import__("json").loads(
                base64.urlsafe_b64decode(body.encode()).decode())
        except Exception as exc:
            raise IAMError("unreadable claims: %s" % exc) from exc
        token_obj = Token(
            agent_id=str(claims.get("agent_id", "")),
            scopes=tuple(claims.get("scopes", [])),
            task_id=str(claims.get("task_id", "")),
            issued_at=int(claims.get("iat", 0)),
            expires_at=int(claims.get("exp", 0)),
        )
        current = int(now if now is not None else self._clock())
        if current >= token_obj.expires_at:
            raise IAMError("token expired")
        if scope is not None and not token_obj.has(scope):
            raise IAMError("missing scope: %s" % scope)
        if task_id is not None and token_obj.task_id not in ("", str(task_id)):
            raise IAMError("token bound to another task")
        return token_obj