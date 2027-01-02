"""COD-03 adoption: this repository's suite has not been weakened.

The detector is one implementation, `mode-audit/test_inventory.py`, shared by all
five trees; this file is the call site. A change that deletes a test, removes an
assertion, or adds a skip or an xfail now fails *this* repository's own suite,
not only a cross-repo audit someone has to remember to run.

A removal declared in `tests/obsolete_tests.json` is excused and still printed.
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



import subprocess
import sys
from pathlib import Path

ROOT = _repo_root()


def _tool():
    """The sibling `mode-audit` checkout, wherever this tree sits."""
    for ancestor in ROOT.parents:
        candidate = ancestor / "mode-audit" / "test_inventory.py"
        if candidate.is_file():
            return candidate
    return None


def test_the_suite_has_not_weakened():
    tool = _tool()
    if tool is None:
        return  # a checkout without the siblings cannot run this comparison
    tests_dir = ("development/code/tests"
                 if (ROOT / "development/code" / "tests").is_dir() else "tests")
    proc = subprocess.run([sys.executable, str(tool), "--repo", str(ROOT),
                           "--since", "HEAD", "--tests-dir", tests_dir],
                          capture_output=True, text=True, timeout=900)
    assert proc.returncode == 0, (proc.stdout[-2000:] + proc.stderr[-800:])
