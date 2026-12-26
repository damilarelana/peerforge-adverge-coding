# adverge/svg_raster.py
"""Rasterize a self-contained SVG for the advisory image reviewer.

The sibling result artifacts are SVG text. The typed decision backend consumes
an image file, so an SVG must be rendered first. Playwright/Chromium is optional:
when it is absent this module returns a typed ``unavailable`` and the caller never
fabricates a review. The renderer is deliberately narrow: script, foreignObject,
inline handlers and external ``src``/``href`` are refused before Chromium sees
them.
"""
from __future__ import annotations

import re
from typing import Any, Dict

from .toolchain import ensure_env

MAX_SVG_BYTES = 2 * 1024 * 1024
_UNSAFE = (
    re.compile(r"<\s*script\b", re.I),
    re.compile(r"<\s*foreignObject\b", re.I),
    re.compile(r"\son[a-z]+\s*=", re.I),
)
_EXTERNAL = re.compile(
    r"(?:src|href)\s*=\s*[\"']\s*(?:https?:)?//", re.I)


def render_svg(svg_text: Any, *, width: int = 768, height: int = 432
               ) -> Dict[str, Any]:
    """Return ``{ok, png, width, height}`` or a typed refusal.

    ``png`` is bytes. The typing is the same shape the advisory review returns:
    an absent renderer is ``unavailable``, never an empty image.
    """
    text = str(svg_text or "")
    if not text.strip():
        return {"ok": False, "unavailable": True, "reason": "empty_svg"}
    if len(text.encode("utf-8", "replace")) > MAX_SVG_BYTES:
        return {"ok": False, "unavailable": True, "reason": "svg_too_large"}
    for pattern in _UNSAFE:
        if pattern.search(text):
            return {"ok": False, "unavailable": True, "reason": "unsafe_svg"}
    if _EXTERNAL.search(text):
        return {"ok": False, "unavailable": True, "reason": "external_reference"}
    ensure_env()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {"ok": False, "unavailable": True, "reason": "playwright_missing"}
    html = (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<style>html,body{margin:0;padding:0;background:transparent}</style>"
        "</head><body>" + text + "</body></html>"
    )
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(
                    viewport={"width": int(width), "height": int(height)})
                page.set_content(html, wait_until="load")
                png = page.screenshot(type="png")
            finally:
                browser.close()
    except Exception as exc:  # noqa: BLE001 - a missing browser is unavailable
        return {"ok": False, "unavailable": True,
                "reason": "renderer_failed: " + str(exc)[:160]}
    if not png.startswith(b"\x89PNG"):
        return {"ok": False, "unavailable": True, "reason": "renderer_not_png"}
    return {"ok": True, "png": png, "width": int(width), "height": int(height)}
