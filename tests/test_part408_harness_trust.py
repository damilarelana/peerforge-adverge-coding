"""PART 408 — the worktree the stage read.

PART 407 sealed the judge. It could not see the one thing a member can do without
touching the judge: edit the *task's own tree* while the stage that judges it is
running. There is no artifact chain in this repository (PART 406 §406.3), so an
edit made after a stage is not chained and cannot be caught later. This Part is
the substitute that costs no chain — two snapshots of the git worktree, before the
first member and after the last, compared — and the honest statement of what it is
not: an observation, not a sandbox.

A non-git checkout reports `not_a_git_worktree`. It never reports a clean tree it
did not measure.

Run: python3 -m pytest -q tests/test_part408_harness_trust.py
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

from adverge.integrity import harness_trust as ht

ROOT = _repo_root()


def _state(head: str, entries) -> dict:
    return {"available": True, "reason": "", "head": head,
            "entries": [{"status": code, "path": path} for code, path in entries]}


def _unavailable(reason: str = "not_a_git_worktree") -> dict:
    return {"available": False, "reason": reason, "head": "", "entries": []}


# ── §1 the snapshot pair ───────────────────────────────────────────────────
def test_the_same_tree_twice_is_no_drift():
    state = _state("abc123", [(" M", "adverge/modes/_common.py")])
    drift = ht.workspace_drift(state, state)
    assert drift["available"] is True
    assert drift["changes"] == []
    assert drift["head_changed"] is False


def test_an_edit_made_during_the_stage_is_one_change():
    before = _state("abc123", [])
    after = _state("abc123", [(" M", "adverge/modes/_common.py")])
    drift = ht.workspace_drift(before, after)
    assert [row["path"] for row in drift["changes"]] == ["adverge/modes/_common.py"]
    assert drift["changes"][0]["before"] == ""
    assert drift["changes"][0]["after"] == " M"


def test_a_status_change_counts_even_when_the_path_was_already_listed():
    before = _state("abc123", [(" M", "pyproject.toml")])
    after = _state("abc123", [("MM", "pyproject.toml")])
    drift = ht.workspace_drift(before, after)
    assert len(drift["changes"]) == 1


def test_a_commit_is_reported_separately_from_an_edit():
    before = _state("abc123", [(" M", "a.py")])
    after = _state("def456", [(" M", "a.py")])
    drift = ht.workspace_drift(before, after)
    assert drift["changes"] == []
    assert drift["head_changed"] is True


def test_an_unavailable_snapshot_is_named_never_clean():
    drift = ht.workspace_drift(_unavailable(), _state("abc123", []))
    assert drift["available"] is False
    assert drift["changes"] == []
    assert drift["reason"]


def test_a_non_git_directory_is_named_not_clean(tmp_path):
    state = ht.workspace_state(tmp_path)
    assert state["available"] is False
    assert state["reason"] == "not_a_git_worktree"


def test_the_runner_writes_are_not_drift(tmp_path):
    """`tasks/` and `workspace/` are the artifact, not sabotage."""
    assert subprocess.run(["git", "init", "-q"], cwd=tmp_path).returncode == 0
    (tmp_path / "tracked.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, capture_output=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t",
                    "commit", "-qm", "base"], cwd=tmp_path, capture_output=True)
    before = ht.workspace_state(tmp_path)
    (tmp_path / "tasks").mkdir()
    (tmp_path / "tasks" / "draft.md").write_text("a draft\n", encoding="utf-8")
    (tmp_path / "workspace").mkdir()
    (tmp_path / "workspace" / "state.json").write_text("{}\n", encoding="utf-8")
    after = ht.workspace_state(tmp_path)
    assert before["available"] and after["available"]
    assert ht.workspace_drift(before, after)["changes"] == []


# ── §2 the stage ───────────────────────────────────────────────────────────
def _roster_row(agent_id: str) -> dict:
    return {"id": agent_id, "harness": agent_id, "api_backend": "deepseek-v4-flash",
            "api_base": "https://api.deepseek.com/v1",
            "command": agent_id, "exec": []}


DRAFTS = {"pi": "# Draft\n\nThe limiter rejects bursts above twelve per second.",
          "omp": "# Draft\n\nA sliding window of twelve with an audit log."}


def _stub_stage(monkeypatch):
    from adverge.modes import _common

    monkeypatch.setattr(_common, "generate", lambda *a, **k: dict(DRAFTS))
    monkeypatch.setattr(_common, "verify_draft",
                        lambda *a, **k: {"pytest": 0, "coverage_line": 0.9,
                                         "coverage_branch": 0.8,
                                         "verification_passed": True})
    return _common


def _run(common, tmp_path, monkeypatch, snapshots):
    states = iter(snapshots)
    monkeypatch.setattr(ht, "workspace_state", lambda *a, **k: next(states, snapshots[-1]))
    config = {"agents": [_roster_row("pi"), _roster_row("omp")],
              "modes": {"swarm_convergence": {"convergence": {"max_rounds": 1}}}}
    return common.run_stage("t408", "a task", 0, config, {}, None, None,
                            task_dir=tmp_path / "tasks" / "t408",
                            agents=["pi", "omp"], rounds=1, do_critique=False)


def test_a_tracked_edit_during_the_stage_withholds_the_claim(tmp_path, monkeypatch):
    common = _stub_stage(monkeypatch)
    result = _run(common, tmp_path, monkeypatch,
                  [_state("abc123", []),
                   _state("abc123", [(" M", "adverge/modes/_common.py")])])
    integrity = result["integrity"]
    assert [row["path"] for row in integrity["workspace"]["changes"]] == \
        ["adverge/modes/_common.py"]
    assert ht.VIOLATION_WORKSPACE_MODIFIED in integrity["reasons"]
    assert integrity["adversarial_claim"] is False
    assert result.get("error") != "workspace_modified", "the work still completes"


def test_a_clean_stage_carries_an_available_snapshot_and_no_reason(tmp_path, monkeypatch):
    """Positive control: the drift reason is not simply always present."""
    common = _stub_stage(monkeypatch)
    state = _state("abc123", [])
    result = _run(common, tmp_path, monkeypatch, [state, state])
    integrity = result["integrity"]
    assert integrity["workspace"]["available"] is True
    assert integrity["workspace"]["changes"] == []
    assert "workspace_modified" not in integrity["reasons"]


def test_an_unmeasured_workspace_does_not_invent_a_reason(tmp_path, monkeypatch):
    """A non-git tree is reported as unmeasured, not as clean and not as sabotage."""
    common = _stub_stage(monkeypatch)
    result = _run(common, tmp_path, monkeypatch, [_unavailable(), _unavailable()])
    integrity = result["integrity"]
    assert integrity["workspace"]["available"] is False
    assert "workspace_modified" not in integrity["reasons"]


def test_the_stage_record_names_the_workspace_block():
    # A reader of a stage record must not have to know this Part exists to see it.
    source = (ROOT / "adverge" / "modes" / "_common.py").read_text(encoding="utf-8")
    assert 'integrity["workspace"] = workspace' in source
    assert "workspace=workspace" in source

def test_the_report_measures_who_can_write_the_gate(tmp_path, monkeypatch):
    """The residual is measured, not just described.

    A harness runs as this user, so it can edit the gate; no in-process check can
    prevent that. What the report can do is say which files this process can write,
    so a deployment that made them read-only has evidence and a development
    checkout does not mistake itself for a sandbox.
    """
    from adverge.integrity import harness_trust as ht

    report = ht.verify_control_plane()
    assert isinstance(report["writable"], list)
    assert set(report["writable"]) <= set(ht.CONTROL_PLANE_CODE)

    monkeypatch.setattr(ht, "CONTROL_PLANE_CODE", ("a.py", "b.py"))
    for name in ("a.py", "b.py"):
        (tmp_path / name).write_text("# %s\n" % name, encoding="utf-8")
        (tmp_path / name).chmod(0o444)
    measurement = ht.trust_plane_writable(tmp_path)
    assert measurement["blocked"] == sorted(measurement["blocked"])
    assert set(measurement["blocked"]) == {"a.py", "b.py"}
