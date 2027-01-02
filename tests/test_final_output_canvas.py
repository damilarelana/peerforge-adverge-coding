"""The shared final-output canvas is present and wired in this product.

The operator's list: rich content types (text, image, video, animation, md),
print, save, structured content with media inside it, a coupled media viewer,
and per-item save. The canvas owns all of them; this test proves the product
ships it and that its final-output reader actually calls it, rather than
keeping a second plain reader as the only path.
"""
from pathlib import Path


def _repo_root(fallback_depth: int):
    _file = Path(__file__).resolve()
    for _candidate in _file.parents:
        if (_candidate / "design").is_dir() and (_candidate / "development").is_dir():
            return _candidate
    return _file.parents[fallback_depth]


ROOT = _repo_root(1) / "development" / "code"

CANVAS = ROOT / "gui/shared/pf-final-canvas.js"
STYLE = ROOT / "gui/shared/pf-final-canvas.css"
READER = ROOT / "gui/frontend/surfaces/surface-work.js"
SHELLS = [ROOT / "index.html", ROOT / "index.html"]

REQUIRED = (
    "PFFinalCanvas",
    "PFDocStyle",                  # the document style engine, when it loaded
    "buildDocMenu",                # Save / Print / PDF dropdowns
    "pane.saveHtml",
    "pane.savePptx",
    "pf-canvas-media-overlay",     # the coupled media viewer
    "pf-canvas-media-panel",
    "pf-canvas-pipeline",          # stage strip
    "pf-canvas-stage is-",         # complete / running / inactive
    "pf-canvas-terminal",          # terminal event log
    "pf-canvas-tabs",              # findings / activity / gaps
    "pf-canvas-print",             # print / PDF
    "saveMedia",
    "planPane",
    "taskPlan",                   # per-item save
    "data-lang-label",            # formal code is named, not anonymous
    "Lean 4",
    "pf-canvas-gloss",
    "pf-canvas-source",
    "pf-canvas-card",
    "pf-canvas-math",
    "temml",
    "data-reading-style",
    "pf-reading-style",
)


def test_the_canvas_ships_and_owns_the_required_surfaces():
    text = CANVAS.read_text(encoding="utf-8")
    for token in REQUIRED:
        assert token in text, token
    style = STYLE.read_text(encoding="utf-8")
    for token in (".pf-canvas-media-overlay", ".pf-canvas-pipeline",
                  ".pf-canvas-log", ".pf-canvas-panes", "@media print",
                  ".pf-canvas-code[data-lang-label]", ".pf-canvas-gloss",
                  ".pf-canvas-source", ".pf-canvas-card", ".pf-canvas-math"):
        assert token in style, token


def test_every_shell_loads_the_canvas():
    for shell in SHELLS:
        text = shell.read_text(encoding="utf-8")
        assert "pf-final-canvas.js" in text, shell
        assert "pf-final-canvas.css" in text, shell
        assert "temml.min.js" in text, shell


def test_the_final_output_reader_uses_the_canvas():
    text = READER.read_text(encoding="utf-8")
    assert "PFFinalCanvas" in text
    assert "PFFinalCanvas.open" in text
    assert "formalFromName" in text
    assert 'lang: "lean"' in text
    assert "formalFiles" in text
    assert "formalOnlyDeliverable" in text
    assert "No answer file." in text
    assert "No English gloss or proof pass is implied." in text


def test_canvas_tabs_support_keyboard_navigation():
    text = CANVAS.read_text(encoding="utf-8")
    assert 'tabs.addEventListener("keydown"' in text
    for key in ("ArrowRight", "ArrowLeft", "ArrowUp", "ArrowDown", "Home", "End"):
        assert key in text, key
    assert '"tabindex"' in text
