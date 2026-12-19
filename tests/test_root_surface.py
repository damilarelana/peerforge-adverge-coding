"""The checkout root is a four-root directory, and nothing else.

The clean-up contract is that a reader looking at the top of the repository sees
`design/`, `development/`, `production/` and `releases/`, plus the handful of
files a version-control host or the packaging step requires to be there.

Two failure shapes are frozen here because they actually happened:

* a session bootstrap in the root `conftest.py` re-created the historical tree as
  symlinks for the duration of a test run; a run that was killed left them behind,
  and the repository then looked unmigrated even though it was not;
* the same bootstrap wrote links into sibling checkouts, so one repository's test
  run polluted four others.

The allowlist is explicit: a new root entry has to be added here in the same
change that adds it, with its reason. `ROOT_META` is that reason table.
"""
from __future__ import annotations

import os
from pathlib import Path

#: The four roots the layout contract defines.
FOUR_ROOTS = {"design", "development", "production", "releases"}

#: Root entries that cannot live inside a root, each with the reason.
ROOT_META = {
    ".git": "version control metadata, read by git at the working-tree root",
    "ci": "inert workflow definitions parked as reference; external CI is intentionally disabled",
    ".gitignore": "git ignore rules, read at the working-tree root",
    "README.md": "the repository entry point a reader opens first",
    "VERSION": "the packaging step reads the version from the checkout root",
    "AGENTS.md": "agent instructions, discovered at the repository root",
    "LICENSE": "the licence text a distributor reads at the repository root",
}

#: Directories a run must never leave at the root. These are the historical names
#: the removed bootstrap used to provide as session links.
FORBIDDEN_LEFTOVERS = {
    "adverge", "gui", "assets", "config", "deploy", "docs", "scripts", "tests",
    "native", "packaging", "reports", "FOUNDATIONS", "tasks", "workspace",
    "ledger", "index.html", "__pycache__", ".pytest_cache",
}


def _checkout_root() -> Path:
    """The directory holding both `design/` and `development/`."""
    here = Path(__file__).resolve()
    for candidate in here.parents:
        if (candidate / "design").is_dir() and (candidate / "development").is_dir():
            return candidate
    raise AssertionError(f"no four-root checkout above {here}")


def test_the_root_holds_only_the_four_roots_and_documented_meta():
    root = _checkout_root()
    allowed = FOUR_ROOTS | set(ROOT_META)
    present = {entry.name for entry in root.iterdir()}
    unexpected = sorted(present - allowed)
    assert not unexpected, (
        f"unexpected entries at the checkout root: {unexpected}. Move each into "
        "design/ development/ production/ or releases/, or add it to ROOT_META "
        "with a reason."
    )


def test_every_required_root_meta_entry_exists():
    root = _checkout_root()
    present = {entry.name for entry in root.iterdir()}
    optional = {"LICENSE", "AGENTS.md"}  # present only where a product needs them
    missing = sorted((FOUR_ROOTS | set(ROOT_META)) - present - optional)
    assert not missing, f"documented root entries that are absent: {missing}"


def test_the_root_carries_no_symlink():
    root = _checkout_root()
    links = sorted(entry.name for entry in root.iterdir() if entry.is_symlink())
    assert not links, f"symlinks at the checkout root: {links}"


def test_no_historical_tree_is_left_at_the_root():
    root = _checkout_root()
    leftovers = sorted({e.name for e in root.iterdir()} & FORBIDDEN_LEFTOVERS)
    assert not leftovers, (
        f"historical names at the checkout root: {leftovers}. They belong under "
        "development/code; a run must not recreate them."
    )


def test_the_test_configuration_lives_with_the_suite():
    """pytest's config and bootstrap belong beside the suite, not at the root."""
    root = _checkout_root()
    assert not (root / "pytest.ini").exists(), "pytest.ini must not be at the root"
    assert not (root / "conftest.py").exists(), "conftest.py must not be at the root"
    assert (root / "development" / "code" / "pytest.ini").is_file()
    assert (root / "development" / "code" / "tests" / "conftest.py").is_file()


def test_the_environment_does_not_redirect_the_suite_root():
    assert "--rootdir" not in os.environ.get("PYTEST_ADDOPTS", ""), (
        "PYTEST_ADDOPTS carries --rootdir; run from development/code instead of "
        "redirecting the root"
    )
