#!/usr/bin/env python3
"""Assemble the disposable production staging tree from the source checkout.

    python3 scripts/stage_production.py              # stage into production/
    python3 scripts/stage_production.py --check      # stage and self-verify
    python3 scripts/stage_production.py --stage /tmp/x
    python3 scripts/stage_production.py --clean      # remove what it staged

`production/code/` is a copy of `development/code/` with caches, virtualenvs and
run state removed: it is what a QA run executes, so that the checkout is never
the thing under test and a released `.deb` is never the thing under test either.
`production/data/` is an empty data skeleton. Both are gitignored and disposable.

Exit 0 only when the staged tree contains no design/development material, the
data skeleton is empty, and the staged code imports from a neutral working
directory with the checkout off `sys.path`.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

#: Run state, caches and build output never belong in a staged tree.
EXCLUDED_DIRS = {
    "__pycache__", ".pytest_cache", ".ruff_cache", ".mypy_cache", ".git",
    ".venv", "venv", "node_modules", "build", "dist", "target", "ledger",
    "tasks", "results", "logs", "context", ".cache", ".test-state",
    "workspace", "references", "artifacts", "data",
}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".log"}
#: Anything that proves the checkout leaked into the stage.
FORBIDDEN = {"design", "development", ".git"}


def _repo_root() -> Path:
    here = Path(__file__).resolve()
    for candidate in here.parents:
        if (candidate / "design").is_dir() and (candidate / "development").is_dir():
            return candidate
    return here.parents[2]


def _ignore(directory: str, names: list[str]) -> set[str]:
    skip = set()
    for name in names:
        if name in EXCLUDED_DIRS:
            # `ledger/` is usually run state, but `adverge/ledger/` is a code
            # package (it carries __init__.py and reducer.py). Excluding the
            # name wholesale made every staged run die with
            # ModuleNotFoundError: No module named 'adverge.ledger'.
            if name == "ledger" and (Path(directory) / name / "__init__.py").is_file():
                continue
            skip.add(name)
        elif Path(name).suffix in EXCLUDED_SUFFIXES:
            skip.add(name)
    return skip


def _drop_runtime_ledger_files(code: Path) -> None:
    """Keep a ledger package's code; remove only the state that sat beside it."""
    for ledger in code.rglob("ledger"):
        if not ledger.is_dir() or not (ledger / "__init__.py").is_file():
            continue
        for path in ledger.iterdir():
            if path.is_file() and path.suffix in {".jsonl", ".db", ".sqlite"}:
                path.unlink()


def stage(root: Path, destination: Path, clean: bool) -> Path:
    app = root / "development" / "code"
    code = destination / "code"
    data = destination / "data"
    if clean:
        for path in (code, data):
            shutil.rmtree(path, ignore_errors=True)
        return destination
    for path in (code, data):
        shutil.rmtree(path, ignore_errors=True)
    shutil.copytree(app, code, ignore=_ignore, symlinks=False)
    _drop_runtime_ledger_files(code)
    data.mkdir(parents=True, exist_ok=True)
    return destination


def verify(destination: Path) -> list[str]:
    problems: list[str] = []
    code = destination / "code"
    data = destination / "data"
    if not code.is_dir():
        return ["no staged code tree"]
    if not data.is_dir():
        problems.append("no data skeleton")
    elif any(data.iterdir()):
        problems.append("the data skeleton is not empty")
    for forbidden in FORBIDDEN:
        if (code / forbidden).exists():
            problems.append("the staged tree carries %s/" % forbidden)
    # The staged tree must import from a neutral cwd with the checkout off the path.
    package = next((name for name in ("adverge", "peerforge", "src", "server")
                    if (code / name / "__init__.py").is_file()
                    or (code / name).is_dir()), None)
    if package is None:
        return problems
    probe = ("import sys; sys.path.insert(0, %r); "
             "import %s; print(%s.__file__)" % (str(code), package, package))
    run = subprocess.run([sys.executable, "-c", probe], cwd="/tmp",
                         capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": "", "PYTHONDONTWRITEBYTECODE": "1"})
    if run.returncode != 0:
        problems.append("the staged tree does not import from a neutral cwd: %s"
                        % (run.stderr.strip().splitlines() or ["?"])[-1])
    elif str(code) not in run.stdout:
        problems.append("the import resolved outside the staged tree: %s" % run.stdout.strip())
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stage", default=None, help="destination (default: <checkout>/production)")
    parser.add_argument("--check", action="store_true", help="stage and self-verify")
    parser.add_argument("--clean", action="store_true", help="remove the staged tree")
    args = parser.parse_args(argv)

    root = _repo_root()
    destination = Path(args.stage) if args.stage else root / "production"
    stage(root, destination, clean=args.clean)
    if args.clean:
        print("cleaned %s" % destination)
        return 0
    problems = verify(destination) if args.check else []
    files = sum(1 for _ in (destination / "code").rglob("*") if _.is_file())
    print("staged %s (%d files)" % (destination, files))
    for problem in problems:
        print("  PROBLEM %s" % problem)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
