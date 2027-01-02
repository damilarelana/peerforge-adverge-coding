"""The additive run-activity copy above the Work tabs."""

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


def test_work_has_an_activity_dock_and_keeps_every_tab():
    src = (ROOT / "gui" / "frontend" / "surfaces" / "surface-work.js").read_text(encoding="utf-8")
    css = (ROOT / "gui" / "frontend" / "shell" / "shell.css").read_text(encoding="utf-8")
    assert "function activityDock" in src
    assert 'testId: "run-activity"' in src
    assert "K.runActivity(" in src
    assert "activityDock()" in src
    for tab in ("summary", "files", "events", "workflow", "agents"):
        assert '"' + tab + '"' in src
    assert ".pf-run-activity" in css
    assert ".pf-run-activity__clock" in css
