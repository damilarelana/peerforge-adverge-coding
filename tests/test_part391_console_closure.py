"""PART 391: coding console terminal and control grammar."""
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



from pathlib import Path

ROOT = _repo_root()
CHECKOUT = ROOT.parent.parent  # repository root: design/, .github, releases
FRONTEND = ROOT / "gui/frontend"


def _read(rel: str) -> str:
    """Read a repository-relative file from whichever root owns it."""
    for base in (ROOT, CHECKOUT):
        candidate = base / rel
        if candidate.is_file():
            return candidate.read_text(encoding="utf-8")
    return (ROOT / rel).read_text(encoding="utf-8")


def test_the_work_surface_knows_the_chain_terminal_words():
    source = (FRONTEND / "surfaces/surface-work.js").read_text(encoding="utf-8")
    for word in ("no_improvement", "no_lift", "winner_selected", "interrupted"):
        assert '"%s"' % word in source, word
    shell = (FRONTEND / "shell/pf-shell.js").read_text(encoding="utf-8")
    for word in ("no_improvement", "no_lift", "winner_selected", "interrupted"):
        assert '"%s"' % word in shell, word


def test_the_runs_surface_reads_the_selected_run_status():
    source = (FRONTEND / "surfaces/surface-runs.js").read_text(encoding="utf-8")
    assert "function runStateOf(state)" in source
    assert "state.detail && state.detail.status" in source
    assert "state.status && state.status.status" not in source
    assert "TERMINAL_RUNS" in source
    assert "actions: ended ? [] : [continueBtn, pauseBtn]" in source
    assert "This run has ended; no decision is recorded." in source


def test_controls_use_the_shared_control_role():
    css = (FRONTEND / "shell/shell.css").read_text(encoding="utf-8")
    assert "--pf-fs-control: var(--pf-c-control);" in css
    assert ".pf-btn {\n  appearance: none;\n  font: inherit;\n  font-size: var(--pf-fs-control);" in css
    assert ".pf-input,\n.pf-select,\n.pf-textarea {\n  font: inherit;\n  font-size: var(--pf-fs-control);" in css
    assert ".pf-model-set .pf-select {\n  width: auto;\n  min-width: 92px;\n  max-width: 168px;\n  padding: 2px 6px;\n  font-size: var(--pf-fs-data);" in css


def test_the_design_doc_names_the_canonical_roles():
    doc = _read("design/OPERATOR-CONSOLE-DENSITY.md")
    assert "--pf-fs-control: 11px;" in doc
    assert "--pf-fs-body: 13px;" in doc
    assert "--pf-fs-title: 14px;" in doc
    assert "Long prose is capped at **92 ch** and set at 13 px." in doc
