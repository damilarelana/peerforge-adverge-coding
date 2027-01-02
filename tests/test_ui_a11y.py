"""Static accessibility assertions for the shell (Part 341).

These are cheap, stable checks over the shipped files: they do not replace a
screen-reader pass, but they fail if the affordances that make the shell usable
without a mouse are removed.
"""
from __future__ import annotations

def _repo_root():
    """The application root: the directory that holds the suite and the code.

    Before the four-root move the checkout root and the application root were the
    same directory, so a module could name either and stay correct. They are now
    different: this returns `development/code`, which is where `adverge/`, `gui/`,
    `scripts/` and `tests/` live. A path that belongs to the repository root
    (`design/`, `.github/`, `README.md`, `releases/`) resolves through `CHECKOUT`.
    """
    _Path = __import__("pathlib").Path
    _file = _Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "pytest.ini").is_file() and (_candidate / "tests").is_dir():
            return _candidate
    return _file.parents[1]



import re
from pathlib import Path

ROOT = _repo_root()
REGISTRY = (ROOT / "gui/frontend/shell/pf-registry.js").read_text(encoding="utf-8")
SHELL = (ROOT / "gui/frontend/shell/pf-shell.js").read_text(encoding="utf-8")
CSS = (ROOT / "gui/frontend/shell/shell.css").read_text(encoding="utf-8")


def test_every_registered_surface_has_an_aria_label():
    surfaces = re.findall(r'id: "([a-z-]+)",\s*\n\s*title: "([^"]+)"', REGISTRY)
    assert len(surfaces) >= 8
    for surface_id, _title in surfaces:
        block = REGISTRY.split('id: "%s"' % surface_id, 1)[1][:600]
        assert 'ariaLabel: "' in block, "surface %s has no ariaLabel" % surface_id


def test_navigation_and_skip_link_are_labelled():
    assert 'aria-label": "Surfaces"' in SHELL
    assert "Skip to content" in SHELL
    assert 'href: "#pf-surface-host"' in SHELL
    assert 'aria-haspopup": "dialog"' in SHELL  # help drawer
    assert 'aria-controls": "pf-help-drawer"' in SHELL


def test_focus_is_visible_and_never_removed_without_a_ring():
    assert ":focus { outline: none; }" in CSS
    assert ":focus-visible {" in CSS
    assert "outline: 2px solid var(--pf-cyan)" in CSS
    # Every outline:none is paired: the base reset with :focus-visible above,
    # the surface host with a focus-within box-shadow, and programmatic focus
    # (data-autofocus) where a ring would be noise.
    assert ".pf-shell:focus-within .pf-surface-host:focus" in CSS
    assert "box-shadow: inset 0 0 0 1px var(--pf-border)" in CSS
    assert ".pf-surface-host[data-autofocus] { outline: none; }" in CSS


def test_live_regions_and_progress_have_names():
    assert 'aria-live' in SHELL
    quality = (ROOT / "gui/frontend/surfaces/surface-quality.js").read_text(encoding="utf-8")
    assert 'aria-label": "Trend value"' in quality
