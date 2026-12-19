"""Visual artifact checks (Part 216, Part 341).

Checks a rendered artifact for the properties a screenshot cannot show: safe
markup, alt text, and text contrast. Contrast is computed from the declared
colours; a missing colour is `unknown`, never assumed accessible.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

HEX = re.compile(r"^#([0-9a-fA-F]{6})$")
UNSAFE = ("<script", "onerror=", "onclick=", "onload=", "javascript:")


def _channel(value: int) -> float:
    ratio = value / 255.0
    return ratio / 12.92 if ratio <= 0.03928 else ((ratio + 0.055) / 1.055) ** 2.4


def luminance(colour: str) -> float:
    match = HEX.match(str(colour))
    if not match:
        raise ValueError("colour must be #rrggbb: %r" % colour)
    raw = match.group(1)
    r, g, b = (int(raw[index:index + 2], 16) for index in (0, 2, 4))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast(foreground: str, background: str) -> float:
    a, b = luminance(foreground), luminance(background)
    lighter, darker = max(a, b), min(a, b)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def check(markup: str, *, foreground: Optional[str] = None,
          background: Optional[str] = None, has_alt: Optional[bool] = None,
          minimum: float = 4.5) -> Dict[str, Any]:
    problems: List[str] = []
    lowered = (markup or "").lower()
    for token in UNSAFE:
        if token in lowered:
            problems.append("unsafe markup: %s" % token)
    if has_alt is False:
        problems.append("image has no alt text")
    ratio = None
    if foreground and background:
        try:
            ratio = contrast(foreground, background)
        except ValueError as exc:
            problems.append(str(exc))
        else:
            if ratio < minimum:
                problems.append("contrast %.2f below %.1f" % (ratio, minimum))
    elif foreground or background:
        problems.append("contrast unknown: one colour missing")
    return {"problems": problems, "ok": not problems,
            "contrast": ratio, "alt": has_alt,
            "safe": not any(token in lowered for token in UNSAFE)}
