"""Stateless agent context preparation (Part 31, Part 8).

Every turn starts from a context built here, never from whatever the previous
turn happened to leave in a global. The builder copies only allowlisted inputs,
bounds the history, and drops secrets unless the caller explicitly includes
them. A missing required input is an error, not an empty string.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

SECRET_KEYS = ("api_key", "secret", "password", "token", "authorization")
MAX_HISTORY = 50


@dataclass
class AgentContext:
    task: str
    role: str
    history: List[Dict[str, Any]] = field(default_factory=list)
    files: List[str] = field(default_factory=list)
    notes: Dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> Dict[str, Any]:
        return {"task": self.task, "role": self.role,
                "history": copy.deepcopy(self.history),
                "files": list(self.files), "notes": dict(self.notes)}


def _redact(mapping: Mapping[str, Any]) -> Dict[str, Any]:
    out = {}
    for key, value in mapping.items():
        lowered = str(key).lower()
        if any(secret in lowered for secret in SECRET_KEYS) and lowered not in (
                "api_key_env",):
            out[key] = "***"
        elif isinstance(value, Mapping):
            out[key] = _redact(value)
        else:
            out[key] = value
    return out


def prepare_agent_context(*, task: str, role: str,
                          history: Optional[Sequence[Mapping[str, Any]]] = None,
                          files: Iterable[str] = (),
                          notes: Optional[Mapping[str, Any]] = None,
                          include_secrets: bool = False,
                          max_history: int = MAX_HISTORY) -> Dict[str, Any]:
    """Build one turn's context from declared inputs only."""
    if not str(task).strip():
        raise ValueError("task is required")
    if not str(role).strip():
        raise ValueError("role is required")
    if max_history < 1:
        raise ValueError("max_history must be >= 1")
    rows = [dict(row) for row in (history or [])][-max_history:]
    data = dict(notes or {})
    if not include_secrets:
        data = _redact(data)
    context = AgentContext(task=str(task), role=str(role), history=rows,
                           files=sorted({str(path) for path in files}),
                           notes=data)
    return context.as_dict()


def new_agent_state() -> Dict[str, Any]:
    """A fresh per-agent state; callers replace it rather than mutate a global."""
    return {"turn": 0, "last_error": None, "tool_calls": 0}
