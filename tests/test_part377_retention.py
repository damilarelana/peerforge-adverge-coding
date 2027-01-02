"""Retention must be provable before it is destructive (Part 377).

Measured on the installed coding service: one directory per attempt under
tasks/, including attempts that blocked before doing any work, and nothing ever
removed them. These tests fix the contract: a dry run and a real run agree,
derived files go, provenance stays unless asked, the newest N runs are kept, and
a pruned run leaves a tombstone rather than vanishing.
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


import json
import os
import sys
import time
from pathlib import Path

import pytest

_REPO = _repo_root()
sys.path.insert(0, str(_REPO))

from adverge.subsystems import retention  # noqa: E402


def _run(root: Path, name: str, state: str, age_days: float) -> Path:
    d = root / name
    d.mkdir(parents=True)
    (d / "task.md").write_text("do the thing", encoding="utf-8")
    (d / "config_receipt.json").write_text("{}", encoding="utf-8")
    (d / "events.jsonl").write_text(
        json.dumps({"type": "graph_transition", "node": "START"}) + "\n" +
        json.dumps({"type": "run_" + state}) + "\n", encoding="utf-8")
    (d / "execugraph.json").write_text("{}", encoding="utf-8")
    (d / "logs").mkdir()
    (d / "logs" / "run.log").write_text("x" * 100, encoding="utf-8")
    stamp = time.time() - age_days * 86400
    os.utime(d / "events.jsonl", (stamp, stamp))
    os.utime(d, (stamp, stamp))
    return d


@pytest.fixture
def tasks(tmp_path):
    root = tmp_path / "tasks"
    root.mkdir()
    _run(root, "blocked-old", "blocked", 40)
    _run(root, "failed-old", "failed", 20)
    _run(root, "done-new", "completed", 0.5)
    return root


def test_state_is_read_from_the_runs_own_events(tasks):
    targets = {t.task_id: t for t in retention.scan(tasks)}
    assert targets["blocked-old"].state == "blocked"
    assert targets["done-new"].state == "completed"


def test_filters_by_state_and_age(tasks):
    got = [t.task_id for t in retention.scan(tasks, states=["blocked", "failed"], older_than_days=30)]
    assert got == ["blocked-old"]
    got = [t.task_id for t in retention.scan(tasks, older_than_days=10)]
    assert set(got) == {"blocked-old", "failed-old"}


def test_the_newest_run_is_kept_by_default(tasks):
    got = [t.task_id for t in retention.scan(tasks, keep=1)]
    assert "done-new" not in got


def test_a_dry_run_removes_nothing(tasks):
    targets = retention.scan(tasks, states=["blocked"])
    result = retention.prune(targets, tasks_dir=tasks, apply=False)
    assert result["applied"] is False
    assert result["runs"] == 1
    assert result["derived_files"] >= 3
    assert (tasks / "blocked-old" / "events.jsonl").exists()


def test_pruning_removes_derived_and_keeps_provenance(tasks):
    targets = retention.scan(tasks, states=["blocked"])
    result = retention.prune(targets, tasks_dir=tasks, apply=True, reason="test")
    assert result["applied"] is True
    run = tasks / "blocked-old"
    assert not (run / "events.jsonl").exists()
    assert not (run / "execugraph.json").exists()
    assert not (run / "logs").exists()
    assert (run / "task.md").exists()
    assert (run / "config_receipt.json").exists()


def test_provenance_goes_only_when_asked(tasks):
    targets = retention.scan(tasks, states=["blocked"])
    retention.prune(targets, tasks_dir=tasks, include_provenance=True, apply=True)
    assert not (tasks / "blocked-old").exists()


def test_every_pruned_run_leaves_a_tombstone(tasks):
    targets = retention.scan(tasks, states=["blocked"])
    retention.prune(targets, tasks_dir=tasks, apply=True, reason="test swept 1")
    lines = (tasks / retention.TOMBSTONE).read_text(encoding="utf-8").splitlines()
    entry = json.loads(lines[-1])
    assert entry["runs"][0]["task_id"] == "blocked-old"
    assert entry["reason"] == "test swept 1"
