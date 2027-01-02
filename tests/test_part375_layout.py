"""Part 375 — four layout fixes found by measuring every surface at 1440 px.

Each one is a defect that existed before this part and that a page-by-page pass
over the live console found:

* Settings → Appearance put two key/value tables side by side in a 270 px pane.
  Both cells are nowrap by default, so their value columns alone overflowed by
  442 px and 130 px — a scrollbar inside a card whose whole purpose is to be
  read, with `ui-monospace, "JetBrai…` and `Open a surface, in rail …` cut off.
* The Overview's recap table printed a full 36-character task id, 230 px of a
  501 px pane, and pushed the table 129 px past its edge.
* Quality's invariants table was 7 px over, enough for a scrollbar under nine
  rows that fit.
* The Runs Inspector repeated the scope panel beside it: recorded, matching,
  filter and search, four numbers stated twice on one screen.

The rule the first three share is that a cell holding prose or a token list
wraps; a cell holding an id or a figure keeps its nowrap. The fourth is that a
fact appears once per screen unless the second place adds a decision.
"""
from gui.backend import main as service

CSS = (service.FRONTEND_DIR / "shell" / "shell.css").read_text(encoding="utf-8")


def source(name):
    return (service.FRONTEND_DIR / "surfaces" / name).read_text(encoding="utf-8")


# --------------------------------------------------------------- the utility

def test_a_prose_cell_can_wrap_instead_of_widening_its_table():
    assert ".pf-table td.pf-wrap, .pf-table th.pf-wrap { white-space: normal; overflow-wrap: anywhere; }" in CSS


def test_the_default_stays_nowrap_so_figures_do_not_reflow():
    assert ".pf-nowrap { white-space: nowrap; }" in CSS


# ------------------------------------------------------------- the three uses

def test_the_interface_footprint_value_wraps():
    assert '{ key: "value", label: "Value", cls: "pf-wrap" }' in source("surface-settings.js")


def test_the_keyboard_action_wraps():
    assert '{ key: "action", label: "Action", cls: "pf-wrap" }' in source("surface-settings.js")


def test_the_quality_statement_wraps():
    quality = source("surface-quality.js")
    assert 'cls: "pf-wrap",\n        format: function (r) {' in quality


# --------------------------------------------------------------- the overview

def test_the_overview_prints_eight_characters_of_the_run_id():
    overview = source("surface-overview.js")
    assert 'text: id.length > 12 ? id.slice(0, 8) : (id || dash()),' in overview
    assert "title: id" in overview, "the whole id stays on hover"


# -------------------------------------------------------------- the inspector

def test_the_runs_inspector_does_not_repeat_the_scope_panel():
    runs = source("surface-runs.js")
    start = runs.index("function renderInspector()")
    unselected = runs[start:start + 1400]
    assert 'title: "Runs scope"' not in unselected, (
        "recorded / matching / filter / search are the scope panel beside the table")
    assert 'title: "Next"' in unselected, "the one section that says what to do stays"


# ------------------------------------------------------------ the native window

def test_the_native_shell_disables_accelerated_compositing_before_webkit_loads():
    """WebKitGTK loses its paint surface on a window state change when the GPU
    path is unavailable; the frame survives and the page goes blank. The
    launcher must set the variable at import, before `gi` loads WebKit."""
    native = (service.REPO_ROOT / "gui" / "native" / "peerforge_native.py").read_text(encoding="utf-8")
    assert 'os.environ.setdefault("WEBKIT_DISABLE_COMPOSITING_MODE", "1")' in native
    assert native.index("WEBKIT_DISABLE_COMPOSITING_MODE") < native.index("def _load_gtk"), (
        "the variable has to be set before the GTK/WebKit import runs")
