"""COD-10: a declared fixed set with by-construction ground truth.

Two rules, and both of them exist because a fixed set is easy to fake:

* **INV-COD-16** — a task's oracle is a test that fails on the shipped `task.py` and
  passes on `reference_solution.py`. A task whose test already passes is
  `invalid_task`: excluded *and counted*, because a free win would otherwise score as
  a solve.
* **INV-COD-17** — the run reports resolve rate **and** `NPcode`, never only one. The
  over-edit study's warning is exactly this: resolve rate alone rewards a large patch,
  since a patch that changes 2.33x the lines passes the same tests.

A task with no reference patch reports `Δdev: null` with a reason — a deviation from
nothing is not a measurement.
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



import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = _repo_root()
SET = ROOT / "docs" / "fixed-set"
SCRIPT = ROOT / "scripts" / "fixed_set_run.py"

sys.path.insert(0, str(ROOT / "scripts"))
import fixed_set_run as FS  # noqa: E402


def test_the_set_has_ten_complete_tasks():
    tasks = sorted(p for p in SET.iterdir() if p.is_dir())
    assert len(tasks) == 10
    for task in tasks:
        for name in ("statement.md", "task.py", "test_task.py", "reference_solution.py"):
            assert (task / name).is_file(), "%s is missing %s" % (task.name, name)


def test_every_task_fails_before_and_passes_after():
    """INV-COD-16, over the whole set rather than a sample."""
    for task in sorted(p for p in SET.iterdir() if p.is_dir()):
        row = FS.validate(task)
        assert row["fails_before"], "%s passes before a fix" % task.name
        assert row["passes_after"], "%s does not pass on its reference" % task.name
        assert row["state"] == "valid", task.name


def test_a_task_that_already_passes_is_invalid_and_counted(tmp_path):
    make = tmp_path / "fs-99"
    make.mkdir(parents=True)
    (make / "task.py").write_text("def f():\n    return 1\n")
    (make / "test_task.py").write_text(
        "from task import f\n\n\ndef test_f():\n    assert f() == 1\n")
    (make / "reference_solution.py").write_text("def f():\n    return 1\n")
    row = FS.validate(make)
    assert row["state"] == "invalid_task"
    assert row["fails_before"] is False


def test_resolve_uses_the_task_s_own_test(tmp_path):
    task = SET / "fs-01"
    assert FS.resolve(task, task / "task.py")["resolved"] is False
    assert FS.resolve(task, task / "reference_solution.py")["resolved"] is True


def test_npcode_is_one_for_a_minimal_reference_patch():
    """Every unit of a minimal patch is needed by the oracle."""
    task = SET / "fs-01"
    block = FS.measure(task, task / "reference_solution.py")
    assert block["necessity_state"] == "measured"
    assert block["npcode"] == 1.0


def test_delta_dev_is_null_without_a_reference_patch(tmp_path):
    task = tmp_path / "fs-98"
    task.mkdir()
    (task / "task.py").write_text("x = 1\n")
    patch = task / "task.py"
    assert FS.dev_delta(task, patch) == {"delta_dev": None,
                                         "reason": "no_reference_patch"}


def test_delta_dev_counts_lines_against_the_reference(tmp_path):
    task = tmp_path / "fs-97"
    task.mkdir()
    (task / "task.py").write_text("x = 1\n")
    (task / "reference_solution.py").write_text("x = 2\n")
    patch = tmp_path / "patch.py"
    patch.write_text("x = 2\ny = 3\n")
    delta = FS.dev_delta(task, patch)
    # the reference changes 2 lines (-x = 1, +x = 2); the patch changes 3
    assert delta["reference_lines"] == 2 and delta["solve_lines"] == 3
    assert delta["delta_dev"] == 1, "one extra changed line over the reference"


def test_the_cli_reports_the_pair_not_one_of_them(tmp_path):
    """INV-COD-17, asserted on the output rather than the intent."""
    solve = tmp_path / "solve"
    for task in sorted(p for p in SET.iterdir() if p.is_dir()):
        (solve / task.name).mkdir(parents=True)
        shutil.copy(task / "reference_solution.py", solve / task.name / "task.py")
    proc = subprocess.run([sys.executable, str(SCRIPT), "--solve", str(solve),
                           "--json"], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(proc.stdout)
    assert report["resolve_rate"] == 1.0
    assert report["npcode"] == 1.0, "the pair must both be reported"
    assert report["delta_dev"] == 0
    assert report["invalid_task"] == []


def test_the_cli_validates_without_a_solve_directory():
    proc = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout
    assert "valid 10" in proc.stdout
    assert "invalid 0" in proc.stdout


def test_a_missing_patch_is_not_a_zero(tmp_path):
    solve = tmp_path / "solve"          # empty: no patches at all
    solve.mkdir()
    proc = subprocess.run([sys.executable, str(SCRIPT), "--solve", str(solve),
                           "--json"], capture_output=True, text=True)
    report = json.loads(proc.stdout)
    assert report["resolve_rate"] == 0.0
    assert report["npcode"] is None, "nothing gradeable is null, not zero"
    assert report["necessity_state"] == "unmeasured"
