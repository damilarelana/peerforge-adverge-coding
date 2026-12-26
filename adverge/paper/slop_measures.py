"""Slop measures (Part 63, Part 129).

Counts hedging and hype markers per claim and returns a score. The score is
reported with its counts; it is not a substitute for reading the text.
"""
from __future__ import annotations

import re
from typing import Any, Dict

HEDGE = re.compile(r"\b(might|could|possibly|perhaps|somewhat)\b", re.I)
HYPE = re.compile(r"\b(revolutionary|seamless|world-class|unprecedented)\b", re.I)


def measure(text: str) -> Dict[str, Any]:
    hedges = HEDGE.findall(text or "")
    hype = HYPE.findall(text or "")
    words = max(1, len((text or "").split()))
    markers = len(hedges) + len(hype)
    return {"words": words, "hedges": len(hedges), "hype": len(hype),
            "score": round(markers / words, 4), "clean": markers == 0}
