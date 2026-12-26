"""The ledger package must survive a clean checkout (PART 411 follow-up).

`adverge/ledger/*` was ignored so runtime JSONL would not be committed. The rule
also caught `__init__.py` and `reducer.py`, so a fresh clone (or a package built
from git) imported a namespace package and every mode died with

    ImportError: cannot import name 'write_ledger_entry' from 'adverge.ledger'

This test fails when the two source files stop being tracked again.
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
from pathlib import Path

import pytest

ROOT = _repo_root()


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def _tracked(relative: str) -> str:
    """The path git records: the four-root layout keeps source under development/code."""
    moved = "development/code/" + relative
    return moved if (ROOT / moved).is_file() else relative


@pytest.mark.skipif(_git("rev-parse", "--show-toplevel").returncode != 0,
                    reason="not a git checkout")
def test_the_ledger_package_is_tracked():
    for relative in ("adverge/ledger/__init__.py", "adverge/ledger/reducer.py"):
        listed = _git("ls-files", "--error-unmatch", _tracked(relative))
        assert listed.returncode == 0, "%s is not tracked; a clean checkout cannot import adverge.ledger" % relative
        assert (ROOT / relative).is_file(), relative


@pytest.mark.skipif(_git("rev-parse", "--show-toplevel").returncode != 0,
                    reason="not a git checkout")
def test_the_ledger_import_is_available_without_runtime_files():
    """The package API is importable even when no ledger JSONL exists."""
    from adverge.ledger import write_ledger_entry

    assert callable(write_ledger_entry)
