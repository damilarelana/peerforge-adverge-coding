"""PART 415 — the runs table fits its pane, and a clipped line says something.

Measured on 2026-12-02 at 1440×900 with the inspector open: the runs pane is
574 px wide and the six-column table wanted 607 px, so `DURATION` was cut and
the row sub-lines painted past their cells and into the next column. Two
separate causes, both in the presentation:

* `.pf-outcome__why` carried `max-width: 22ch` with no clipping, so the cap did
  nothing and the sentence overflowed its cell;
* a dense cell's `pf-cell__sub` had no cap at all, so `7/7 FINAL_OUTPUT` ran
  into `Started` and `Duration`.

The fix caps and clips both, and buys the last few pixels from the header's
tracking and the dense cell's padding — no column removed, no value hidden, and
the full text of every clipped line stays in its `title`.
"""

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


from pathlib import Path

ROOT = _repo_root()
SHELL_CSS = ROOT / "gui" / "frontend" / "shell" / "shell.css"
RUNS_JS = ROOT / "gui" / "frontend" / "surfaces" / "surface-runs.js"


def _css():
    return SHELL_CSS.read_text(encoding="utf-8")


def _runs():
    return RUNS_JS.read_text(encoding="utf-8")


def test_a_capped_line_is_also_clipped():
    css = _css()
    start = css.index(".pf-outcome__why {")
    rule = css[start:css.index("}", start)]
    assert "max-width:" in rule
    assert "overflow: hidden" in rule, "a cap without clipping is not a cap"
    assert "text-overflow: ellipsis" in rule


def test_dense_sub_lines_obey_their_cell():
    css = _css()
    assert ".pf-table--dense .pf-cell__sub:not(.pf-runs-step)" in css
    start = css.index(".pf-table--dense .pf-cell__sub:not(.pf-runs-step)")
    rule = css[start:css.index("}", start)]
    assert "overflow: hidden" in rule and "text-overflow: ellipsis" in rule
    # The runs step line keeps its own, wider cap rather than being narrowed.
    assert ".pf-runs-step {" in css
    step = css[css.index(".pf-runs-step {"):]
    assert "max-width: 7.5rem" in step[:220]


def test_dense_cells_pay_for_the_width_themselves():
    css = _css()
    start = css.index(".pf-table--dense th,\n.pf-table--dense td {")
    rule = css[start:css.index("}", start)]
    assert "padding: 1px 6px" in rule
    assert ".pf-table--dense th { letter-spacing: 0.05em; }" in css


def test_the_step_line_names_the_position_not_the_engine_node():
    """`7/7 FINAL_OUTPUT` clipped to 7.5rem read as `7/7 FINAL_OUTP…`."""
    js = _runs()
    start = js.index("function startedSub(")
    body = js[start:js.index("function table()", start)]
    assert 'return "step " + r.step.index + " of " + r.step.total;' in body
    assert 'r.step.index + "/" + r.step.total + " " + r.step.node' not in body
    # The identifier is not dropped, it moves to the title.
    assert 'var subTitle = r.step && r.step.node ? sub + " · " + r.step.node : sub;' in js
    assert "title: subTitle" in js
