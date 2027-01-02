"""Last-run planned-vs-actual view: backend normalisation and Agents-page render."""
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
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from gui.backend import main as service

ROOT = _repo_root()
HARNESS = ROOT / "tests" / "agent_plan_dom_harness.mjs"
NODE = shutil.which("node")


def _task(root: Path, task_id: str, result, mtime: int) -> Path:
    directory = root / task_id
    directory.mkdir(parents=True)
    path = directory / "result.json"
    path.write_text(json.dumps(result), encoding="utf-8")
    os.utime(path, (mtime, mtime))
    return path


def test_last_run_reads_newest_plan_and_attempts(tmp_path):
    tasks = tmp_path / "tasks"
    _task(tasks, "older", {
        "task_id": "older", "mode": "swarm_solo", "status": "completed",
        "plan": {"selected": ["old"], "fallback": [], "source": "mode-default"},
        "agent_attempts": [{"agent": "old", "status": "passed"}],
    }, mtime=100)
    _task(tasks, "newest", {
        "task_id": "newest", "mode": "swarm_convergence",
        "status": "completed", "updated_at": "2026-01-02T03:04:05Z",
        "plan": {"selected": ["a", "b"], "min_agents": 2, "max_agents": 4,
                 "preferred": "a", "fallback": ["b", "c"],
                 "source": "mode-default"},
        "agent_attempts": [
            {"agent": "a", "status": "passed", "error": None},
            {"agent": "c", "status": "failed", "error": "provider timeout"},
        ],
    }, mtime=200)

    payload = service._last_run_summary(tasks)

    assert payload == {
        "task_id": "newest",
        "updated_at": "2026-01-02T03:04:05Z",
        "mode": "swarm_convergence",
        "status": "completed",
        "plan_available": True,
        "planned": {"selected": ["a", "b"], "min_agents": 2, "max_agents": 4,
                    "preferred": "a", "fallback": ["b", "c"],
                    "source": "mode-default"},
        "actual": {
            "attempts": [
                {"agent": "a", "outcome": "passed", "detail": ""},
                {"agent": "c", "outcome": "failed", "detail": "provider timeout"},
            ],
            "agents": ["a", "c"], "count": 2,
        },
        "match": {"identical": False, "missing": ["b"], "extra": ["c"]},
    }


def test_last_run_is_empty_safe_and_falls_back_to_members(tmp_path):
    assert service._last_run_summary(tmp_path / "absent") is None
    assert service._last_run_summary(tmp_path) is None

    tasks = tmp_path / "tasks"
    _task(tasks, "members-only", {
        "task_id": "members-only", "mode": "swarm_sequential",
        "status": "aborted", "updated_at": 1,
        "members": [{"harness": "x", "agent": "x"},
                    {"agent": "y", "harness": None}],
    }, mtime=100)
    (tasks / "broken").mkdir()
    (tasks / "broken" / "result.json").write_text("{not json", encoding="utf-8")
    os.utime(tasks / "broken" / "result.json", (200, 200))

    payload = service._last_run_summary(tasks)
    assert payload["task_id"] == "members-only", "an unreadable newest record is skipped"
    assert payload["planned"] is None and payload["plan_available"] is False
    assert payload["actual"]["attempts"] == []
    assert payload["actual"] == {"attempts": [], "agents": ["x", "y"], "count": 2}
    assert payload["match"] == {"identical": False, "missing": [], "extra": []}
    assert payload["updated_at"] == 1


MODE = {
    "mode": "swarm_convergence",
    "pool": ["opencode", "pi", "omp"],
    "selected": ["opencode", "pi"],
    "min_agents": 2, "max_agents": 2,
    "preferred": "opencode",
    "fallback": ["pi", "omp"],
    "roles": {}, "sequence": None,
    "source": "mode-default", "warnings": [],
}
ROSTER = [
    {"id": "opencode", "harness": "opencode", "schedulable": True, "status": "routable"},
    {"id": "pi", "harness": "pi", "schedulable": True, "status": "routable"},
    {"id": "omp", "harness": "omp", "schedulable": True, "status": "routable"},
]


def _payload(last_run):
    return {"roster": ROSTER, "modes": [MODE], "last_run": last_run}


@pytest.fixture(scope="module")
def dom_snapshot(tmp_path_factory):
    if NODE is None:
        pytest.skip("node is not installed; the DOM harness needs node")
    fixtures = {
        "empty": _payload(None),
        "run": _payload({
            "task_id": "run-1", "updated_at": "2026-01-02T03:04:05Z",
            "mode": "swarm_convergence", "status": "completed",
            "plan_available": True,
            "planned": {"selected": ["opencode", "pi"], "min_agents": 2,
                        "max_agents": 2, "preferred": "opencode",
                        "fallback": ["pi", "omp"], "source": "mode-default"},
            "actual": {"attempts": [
                {"agent": "opencode", "outcome": "passed", "detail": ""},
                {"agent": "omp", "outcome": "failed", "detail": "timeout"},
            ], "agents": ["opencode", "omp"], "count": 2},
            "match": {"identical": False, "missing": ["pi"], "extra": ["omp"]},
        }),
        "no-plan": _payload({
            "task_id": "run-2", "updated_at": 1,
            "mode": "swarm_solo", "status": "failed",
            "plan_available": False, "planned": None,
            "actual": {"attempts": [
                {"agent": "opencode", "outcome": "failed", "detail": "spawn error"},
            ], "agents": ["opencode"], "count": 1},
            "match": {"identical": False, "missing": [], "extra": []},
        }),
    }
    tmp = tmp_path_factory.mktemp("agent_plan_last_run")
    fixtures_path = tmp / "fixtures.json"
    fixtures_path.write_text(json.dumps(fixtures), encoding="utf-8")
    result = subprocess.run([NODE, str(HARNESS), str(fixtures_path)],
                            cwd=str(ROOT), capture_output=True, text=True,
                            timeout=180)
    assert result.returncode == 0, result.stderr[-2000:]
    return json.loads(result.stdout)


def test_agents_page_renders_last_run_and_empty_state(dom_snapshot):
    empty = dom_snapshot["empty"]["before"]["text"]
    assert "No run recorded." in empty

    run = dom_snapshot["run"]["before"]["text"]
    assert "Task run-1 · swarm_convergence · completed" in run
    assert "Planned: opencode → pi" in run
    assert "Actual attempts: opencode → passed · omp → failed" in run
    assert "The actual run differs: not attempted pi; unplanned omp." in run

    no_plan = dom_snapshot["no-plan"]["before"]["text"]
    assert "plan was not recorded, so planned vs actual cannot be compared." in no_plan
    assert "Actual attempts: opencode → failed" in no_plan
    assert "differs:" not in no_plan


def test_agents_page_source_reads_last_run():
    source = (ROOT / "gui/frontend/surfaces/surface-settings.js").read_text(
        encoding="utf-8")
    assert "state.agentPlan.last_run" in source
    assert "agent-last-run" in source
