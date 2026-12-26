"""Memory sanitisation (Part 53) — recency, confidence, relevance."""
from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List, Mapping

from adverge import timeutil

DEFAULTS = {"enabled": True, "recency_days": 30, "confidence_threshold": 0.6,
            "relevance_enabled": True, "recency_enabled": True,
            "confidence_enabled": True}


def _cfg(config: Mapping[str, Any]) -> Dict[str, Any]:
    meta = config.get("meta", {}) if isinstance(config, Mapping) else {}
    settings = meta.get("memory_sanitisation", {}) if isinstance(meta, dict) else {}
    out = dict(DEFAULTS)
    if isinstance(settings, dict):
        out.update(settings)
    return out


def sanitise_entries(entries: Iterable[Mapping[str, Any]],
                     config: Mapping[str, Any], task_description: str = ""
                     ) -> List[Dict[str, Any]]:
    """Return the entries that survive all enabled filters."""
    settings = _cfg(config)
    if not settings.get("enabled", True):
        return [dict(entry) for entry in entries]
    terms = set(re.findall(r"[a-z]{4,}", (task_description or "").lower()))
    kept: List[Dict[str, Any]] = []
    for entry in entries:
        if settings.get("recency_enabled", True):
            ts = entry.get("ts") or entry.get("updated_at")
            if ts:
                try:
                    if timeutil.age_days(str(ts)) > float(settings["recency_days"]):
                        continue
                except ValueError:
                    pass
        if settings.get("confidence_enabled", True):
            confidence = entry.get("confidence")
            if isinstance(confidence, (int, float)):
                if float(confidence) < float(settings["confidence_threshold"]):
                    continue
        if settings.get("relevance_enabled", True) and terms:
            text = (str(entry.get("title", "")) + " " + str(entry.get("text", ""))).lower()
            if text.strip() and not (terms & set(re.findall(r"[a-z]{4,}", text))):
                continue
        kept.append(dict(entry))
    return kept


def sanitise_context(raw: str, config: Mapping[str, Any]) -> str:
    """Text form: sanitisation is a no-op for prose memory files.

    The prose files (SKILLS/CONSTRAINTS/KNOWLEDGE) are human-curated and carry
    no per-line metadata, so filtering them would be a guess. Structured
    entries go through ``sanitise_entries``; prose is returned unchanged.
    """
    return raw or ""