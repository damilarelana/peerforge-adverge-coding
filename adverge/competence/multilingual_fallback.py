"""Language fallback (Part 63).

Answers in the requested language only when a translation exists; otherwise it
falls back to English and says so. It never returns an empty string as if the
answer were translated.
"""
from __future__ import annotations

from typing import Any, Dict, Mapping, Optional


def resolve(text: str, translations: Mapping[str, str], *,
            language: str) -> Dict[str, Any]:
    if not str(text).strip():
        raise ValueError("text is required")
    requested = (language or "en").lower()
    if requested in translations and str(translations[requested]).strip():
        return {"text": translations[requested], "language": requested,
                "fallback": False}
    return {"text": text, "language": "en", "requested": requested,
            "fallback": requested != "en"}
