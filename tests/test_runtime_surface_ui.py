"""The coding console draws the quiet runtime chip (PART 426 §426.5)."""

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
CHIP = ROOT / "gui" / "frontend" / "shell" / "pf-statusbar.js"
INDEX = ROOT / "index.html"
BOOT = ROOT / "gui" / "frontend" / "shell" / "pf-boot.js"


def test_the_console_loads_a_runtime_chip_from_the_status_route():
    source = CHIP.read_text(encoding="utf-8")
    assert "/api/v3/runtime/status" in source
    assert "status_line" in source
    assert "unit.label" in source
    assert "pf-statusbar__runtime" in source
    assert "PF.runtimeChip" in source
    assert "pf-statusbar.js" in INDEX.read_text(encoding="utf-8")
    assert "runtimeChip" in (ROOT / "gui" / "frontend" / "shell" / "pf-shell.js").read_text(encoding="utf-8")
