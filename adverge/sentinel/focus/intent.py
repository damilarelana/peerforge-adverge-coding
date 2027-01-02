"""Exploration-intent detection (Part 165, FOCUS-6).

A declared exploration exempts the agent from drift. Detection is textual and
explicit: it looks for the phrase in reasoning, a file, or a steer entry, and
returns None when nothing is declared.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from adverge.sentinel.focus.base import ExplorationIntent

MARKERS = ("exploring", "exploration", "spike", "off-plan by design")
DEFAULT_TTL = 30


def _find(text: str, event_index: int, ttl: int) -> Optional[ExplorationIntent]:
    lowered = (text or "").lower()
    if any(marker in lowered for marker in MARKERS):
        return ExplorationIntent(reason="declared in text", event_index=event_index,
                                 ttl_events=max(1, int(ttl)))
    return None


def detect_from_reasoning(text: str, event_index: int, *,
                          ttl_events: int = DEFAULT_TTL) -> Optional[ExplorationIntent]:
    return _find(text, event_index, ttl_events)


def detect_from_file(workspace: Path | str, event_index: int, *,
                     name: str = "EXPLORATION.md",
                     ttl_events: int = DEFAULT_TTL) -> Optional[ExplorationIntent]:
    target = Path(workspace) / name
    if not target.is_file():
        return None
    try:
        return _find(target.read_text(encoding="utf-8"), event_index, ttl_events)
    except (OSError, UnicodeDecodeError):
        return None


def detect_from_steer(entry: Dict[str, Any], event_index: int, *,
                      ttl_events: int = DEFAULT_TTL) -> Optional[ExplorationIntent]:
    text = str(entry.get("message") or entry.get("text") or "")
    return _find(text, event_index, ttl_events)
