"""Every coding HTML guide has a keyboard bypass link to a focusable main."""
from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_PAGES = [
    _ROOT / "docs" / "user-guide" / "index.html",
    _ROOT / "docs" / "user-guide" / "reference.html",
]


def _has_skip_target(html: str) -> bool:
    match = re.search(r'<a class="pf-skip-link" href="#([^"]+)">Skip to main content</a>', html)
    if not match:
        return False
    target = match.group(1)
    return re.search(
        rf'<main[^>]*\bid="{re.escape(target)}"[^>]*tabindex="-1"',
        html,
    ) is not None


def test_guide_pages_have_a_skip_link_targeting_a_focusable_main():
    for page in _PAGES:
        raw = page.read_bytes()
        assert b"\x00" not in raw, page.name
        assert _has_skip_target(raw.decode("utf-8")), page.name
