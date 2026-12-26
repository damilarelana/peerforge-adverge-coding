"""Blind review payloads (Part 31).

A reviewer should judge the artifact, not the author. This module strips
identity-bearing fields and refuses a payload that still contains a known
identity token, so anonymity is checked rather than assumed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Mapping

IDENTITY_KEYS = {"agent", "agent_id", "author", "model", "provider", "session",
                 "run_id", "path", "root", "user", "email"}
IDENTITY_PATTERN = re.compile(r"(/home/[^\s]+|/media/[^\s]+|[A-Za-z]:\\\\Users\\\\[^\s]+)")


@dataclass(frozen=True)
class BlindPayload:
    body: Any
    stripped: List[str]
    leaks: List[str]

    @property
    def clean(self) -> bool:
        return not self.leaks

    def as_dict(self) -> Dict[str, Any]:
        return {"body": self.body, "stripped": list(self.stripped),
                "leaks": list(self.leaks), "clean": self.clean}


def _walk(value: Any, stripped: List[str], leaks: List[str], key: str = "") -> Any:
    if isinstance(value, Mapping):
        out = {}
        for name, child in value.items():
            if str(name).lower() in IDENTITY_KEYS:
                stripped.append(str(name))
                continue
            out[name] = _walk(child, stripped, leaks, str(name))
        return out
    if isinstance(value, (list, tuple)):
        return [_walk(item, stripped, leaks, key) for item in value]
    if isinstance(value, str):
        for match in IDENTITY_PATTERN.finditer(value):
            leaks.append(match.group(0))
    return value


def blind(payload: Mapping[str, Any]) -> BlindPayload:
    if not isinstance(payload, Mapping):
        raise ValueError("payload must be a mapping")
    stripped: List[str] = []
    leaks: List[str] = []
    body = _walk(payload, stripped, leaks)
    return BlindPayload(body, sorted(set(stripped)), sorted(set(leaks)))


def require_clean(payload: Mapping[str, Any]) -> Dict[str, Any]:
    result = blind(payload)
    if not result.clean:
        raise ValueError("payload still identifies a location: %s" % result.leaks)
    return result.as_dict()
