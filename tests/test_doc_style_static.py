"""Coding's strict style policy and the print stylesheet it links.

The console's CSP is `style-src 'self'`, so the preview document cannot carry
an inline `<style>`. Coding links a pre-generated stylesheet from
`gui/shared/doc-print/`; this test regenerates every combination through the
shipped engine and compares the bytes, so the committed files cannot drift.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest


def _repo_root() -> Path:
    _file = Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "pytest.ini").is_file() and (_candidate / "tests").is_dir():
            return _candidate
    return _file.parents[1]


ROOT = _repo_root()
HARNESS = ROOT / "tests" / "doc_style_harness.mjs"
MODULE = ROOT / "gui" / "shared" / "pf-doc-style.js"
STATIC = ROOT / "gui" / "shared" / "doc-print"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(
    not NODE or not HARNESS.is_file() or not MODULE.is_file() or not STATIC.is_dir(),
    reason="the static print stylesheet or its Node harness is unavailable",
)


@pytest.fixture(scope="session")
def generated(tmp_path_factory):
    out = tmp_path_factory.mktemp("doc-print-css")
    proc = subprocess.run(
        [NODE, str(HARNESS), str(MODULE), str(out)],
        capture_output=True, text=True, timeout=120, check=False,
    )
    assert proc.returncode == 0, proc.stderr
    return out


def test_every_committed_stylesheet_matches_the_engine(generated):
    names = sorted(path.name for path in STATIC.glob("*.css"))
    assert names, "gui/shared/doc-print has no stylesheet"
    for name in names:
        expected = (generated / name).read_text(encoding="utf-8")
        actual = (STATIC / name).read_text(encoding="utf-8")
        assert actual == expected, name


def test_the_stylesheet_set_is_complete(generated):
    expected = {path.name for path in generated.glob("*.css")}
    actual = {path.name for path in STATIC.glob("*.css")}
    assert actual == expected


def test_the_shell_sets_the_stylesheet_base():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert 'data-stylesheet-base="gui/shared/doc-print"' in html


def test_style_and_format_tabs_support_keyboard_navigation():
    text = MODULE.read_text(encoding="utf-8")
    assert 'styleTabs.addEventListener("keydown"' in text
    assert 'formatTabs.addEventListener("keydown"' in text
    for key in ("ArrowRight", "ArrowLeft", "ArrowUp", "ArrowDown", "Home", "End"):
        assert key in text, key
    assert 'styleButtons[id].setAttribute("aria-pressed"' not in text
    assert 'formatButtons[id].setAttribute("aria-pressed"' not in text
