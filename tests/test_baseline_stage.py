"""The baseline stage accepts a directory pathspec.

`src/` is the normal pathspec a step commits. `git diff --cached` names files,
so an exact-string comparison aborted every step that touched a directory with
"staged pathspec mismatch". This test pins containment and the outside-path
refusal.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from adverge.runner.baseline import BaselineError, GitWorktreeBaseline


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True,
                   capture_output=True, text=True)


def _repo(tmp: Path) -> Path:
    _git(tmp, "init", "-q")
    _git(tmp, "config", "user.email", "test@example.test")
    _git(tmp, "config", "user.name", "Test")
    (tmp / "src").mkdir()
    (tmp / "src" / "main.py").write_text("def add(a, b):\n    return a + b\n")
    (tmp / "tests").mkdir()
    (tmp / "tests" / "test_main.py").write_text("from src.main import add\n")
    _git(tmp, "add", "-A")
    _git(tmp, "commit", "-q", "-m", "base")
    return tmp


def test_a_directory_pathspec_stages_its_files(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo / "src" / "main.py").write_text("def add(a, b):\n    return a + b + 0\n")
    baseline = GitWorktreeBaseline(repo)
    baseline.stage(repo, ["src/", "tests/test_main.py"])
    staged = subprocess.run(["git", "diff", "--cached", "--name-only"],
                            cwd=repo, capture_output=True, text=True,
                            check=True).stdout.split()
    assert staged == ["src/main.py"]


def test_a_path_outside_the_pathspec_is_refused(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo / "outside.py").write_text("x = 1\n")
    baseline = GitWorktreeBaseline(repo)
    with pytest.raises(BaselineError):
        baseline.stage(repo, ["src/"])


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_stage_skips_ignored_untracked_cache_paths(tmp_path: Path) -> None:
    """A pathspec naming an ignored __pycache__ file must not fail `git add`."""
    repo = _repo(tmp_path)
    (repo / ".gitignore").write_text("__pycache__/\n*.pyc\n", encoding="utf-8")
    _git(repo, "add", ".gitignore")
    _git(repo, "commit", "-q", "-m", "ignore cache")
    _write(repo / "src" / "__pycache__" / "main.cpython-312.pyc", "junk\n")
    _write(repo / "src" / "main.py", "def add(a, b):\n    return a + b + 1\n")

    baseline = GitWorktreeBaseline(repo)
    baseline.stage(repo, ["src/__pycache__/main.cpython-312.pyc", "src/main.py"])
    staged = subprocess.run(["git", "diff", "--cached", "--name-only"],
                            cwd=repo, capture_output=True, text=True,
                            check=True).stdout.split()
    assert staged == ["src/main.py"]


def test_a_tracked_file_under_an_ignored_directory_is_updated(
        tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    (repo / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
    # A cache file can already be tracked in a repository that later ignored
    # the directory. Deleting it must stage the deletion; a fresh cache file in
    # the same ignored directory must stay out of the commit.
    _write(repo / "src" / "__pycache__" / "old.pyc", "old\n")
    _git(repo, "add", "-f", ".gitignore", "src/__pycache__/old.pyc")
    _git(repo, "commit", "-q", "-m", "tracked cache")
    (repo / "src" / "__pycache__" / "old.pyc").unlink()
    _write(repo / "src" / "__pycache__" / "new.pyc", "new\n")
    _write(repo / "src" / "main.py", "def add(a, b):\n    return a + b + 2\n")

    baseline = GitWorktreeBaseline(repo)
    baseline.stage(repo, ["src/"])
    staged = subprocess.run(["git", "diff", "--cached", "--name-only"],
                            cwd=repo, capture_output=True, text=True,
                            check=True).stdout.split()
    assert staged == ["src/__pycache__/old.pyc", "src/main.py"]
    ref = baseline.commit(repo, "step\n", pathspec=["src/"])
    committed = subprocess.run(
        ["git", "show", "--name-only", "--format=", ref.split(":", 1)[1]],
        cwd=repo, capture_output=True, text=True, check=True).stdout.split()
    assert committed == ["src/__pycache__/old.pyc", "src/main.py"]
    assert (repo / "src" / "__pycache__" / "new.pyc").is_file()
