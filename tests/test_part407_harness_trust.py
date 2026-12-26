"""PART 407 — the gate that outlives the stage.

PART 404 recorded the excluded vendor, PART 405 the untrusted span and the
unattributed member, PART 406 the route floor and the read receipt. Every one of
those checks is a function in a file, and a harness runs as the same user as the
runner: it can edit the file. The sabotage this Part answers is not a bad draft —
it is the gate being made to pass.

Three claims, each measured rather than asserted:

* the code that decides trust is compared with a sealed manifest, and the
  manifest with its committed copy at `HEAD`;
* a mismatch refuses the stage instead of labelling the result;
* an executable that changes *while* the stage holds the pool withholds the
  claim, and is attributed to this stage rather than the next one.

Two divergences from the research Part are stated, not papered over: this
repository has no artifact chain, so the stage record carries the input digests
instead of chaining them, and there is no strike ledger to compare against a
chain (PART 406 §406.3).

Run: python3 -m pytest -q tests/test_part407_harness_trust.py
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
import subprocess
import sys
from pathlib import Path

import pytest

from adverge.integrity import harness_trust as ht

ROOT = _repo_root()


# ── §1 the control plane ───────────────────────────────────────────────────
def _seal(tmp: Path, files=("a.py", "b.py")) -> Path:
    """A tmp control plane: the files, the manifest, and the module list."""
    for name in files:
        if not (tmp / name).exists():
            (tmp / name).write_text("# %s\n" % name, encoding="utf-8")
    (tmp / "adverge" / "integrity").mkdir(parents=True, exist_ok=True)
    payload = {"part": "407", "generated_by": "test",
               "files": {name: ht.file_digest(tmp / name) for name in files}}
    (tmp / ht.CONTROL_MANIFEST_PATH).write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return tmp


def test_a_sealed_tree_verifies(tmp_path, monkeypatch):
    monkeypatch.setattr(ht, "CONTROL_PLANE_CODE", ("a.py", "b.py"))
    _seal(tmp_path)
    report = ht.verify_control_plane(tmp_path)
    assert report["ok"] is True, report
    assert report["verdict"] == "intact"
    assert report["checked"] == 2
    assert report["anchor"] == "worktree"


def test_an_edited_trust_file_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(ht, "CONTROL_PLANE_CODE", ("a.py", "b.py"))
    _seal(tmp_path)
    (tmp_path / "a.py").write_text("# a.py\n# and one line the manifest never saw\n",
                                   encoding="utf-8")
    report = ht.verify_control_plane(tmp_path)
    assert report["ok"] is False
    assert report["verdict"] == "modified"
    assert [row["path"] for row in report["changed"]] == ["a.py"]
    assert "a.py" in report["reason"]


def test_a_manifest_that_omits_a_trust_file_is_uncovered(tmp_path, monkeypatch):
    monkeypatch.setattr(ht, "CONTROL_PLANE_CODE", ("a.py", "b.py", "c.py"))
    _seal(tmp_path, files=("a.py", "b.py"))
    report = ht.verify_control_plane(tmp_path)
    assert report["ok"] is False
    assert report["uncovered"] == ["c.py"]


def test_a_missing_manifest_is_absent_not_clean(tmp_path, monkeypatch):
    monkeypatch.setattr(ht, "CONTROL_PLANE_CODE", ("a.py",))
    (tmp_path / "a.py").write_text("# a\n", encoding="utf-8")
    report = ht.verify_control_plane(tmp_path)
    assert report["ok"] is False
    assert report["verdict"] == "absent"
    assert report["checked"] == 0


def _git(tmp: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(tmp), "-c", "user.email=t@example.invalid",
         "-c", "user.name=Test", *args],
        capture_output=True, text=True)


def test_the_manifest_must_match_head(tmp_path, monkeypatch):
    monkeypatch.setattr(ht, "CONTROL_PLANE_CODE", ("a.py",))
    _seal(tmp_path, files=("a.py",))
    assert _git(tmp_path, "init", "-q").returncode == 0
    assert _git(tmp_path, "add", "-A").returncode == 0
    assert _git(tmp_path, "commit", "-q", "-m", "seal").returncode == 0
    assert ht.verify_control_plane(tmp_path)["anchor"] == "head"
    assert ht.verify_control_plane(tmp_path)["ok"] is True

    (tmp_path / "a.py").write_text("# a.py\n# sabotaged\n", encoding="utf-8")
    _seal(tmp_path, files=("a.py",))
    report = ht.verify_control_plane(tmp_path)
    assert report["ok"] is False
    assert report["manifest_changed"] is True


def test_the_repository_manifest_covers_every_trust_file():
    manifest = ht.control_plane_manifest(ROOT)
    assert manifest["files"], "the shipped manifest is missing"
    assert set(ht.CONTROL_PLANE_CODE) <= set(manifest["files"])


# ── §2 the stage ───────────────────────────────────────────────────────────
def _roster_row(agent_id: str, *, backend: str = "deepseek-v4-flash") -> dict:
    return {"id": agent_id, "harness": agent_id, "api_backend": backend,
            "api_base": "https://api.deepseek.com/v1",
            "command": agent_id, "exec": []}


def _refused(monkeypatch, tmp_path):
    from adverge.modes import _common

    report = {"ok": False, "verdict": "modified", "anchor": "head",
              "reason": "1 control-plane file(s) differ from the sealed manifest (a.py)",
              "checked": 12, "changed": [{"path": "a.py", "expected": "0" * 12,
                                          "actual": "1" * 12}],
              "missing": [], "uncovered": [], "manifest_changed": False, "data": {}}
    monkeypatch.setattr(ht, "verify_control_plane", lambda *a, **k: dict(report))
    calls = []
    monkeypatch.setattr(_common, "generate",
                        lambda *a, **k: calls.append("generate") or {})
    config = {"agents": [_roster_row("pi"), _roster_row("omp")]}
    result = _common.run_stage("t407", "a task", 0, config, {}, None, None,
                               task_dir=tmp_path / "tasks" / "t407",
                               agents=["pi", "omp"])
    return result, calls


def test_a_stage_refuses_a_modified_gate(tmp_path, monkeypatch):
    result, calls = _refused(monkeypatch, tmp_path)
    assert result["status"] == "failed"
    assert result["error"] == "control_plane_modified"
    assert result["control_plane"]["verdict"] == "modified"
    assert calls == [], "nothing was generated"


DRAFTS = {"pi": "# Draft\n\nThe limiter rejects bursts above twelve per second.",
          "omp": "# Draft\n\nA sliding window of twelve with an audit log."}


def _stub_stage(monkeypatch):
    """A stage that completes without a model call, so the record is reachable."""
    from adverge.modes import _common

    monkeypatch.setattr(_common, "generate", lambda *a, **k: dict(DRAFTS))
    monkeypatch.setattr(_common, "verify_draft",
                        lambda *a, **k: {"pytest": 0, "coverage_line": 0.9,
                                         "coverage_branch": 0.8,
                                         "verification_passed": True})
    return _common


def test_a_clean_gate_does_not_refuse(tmp_path, monkeypatch):
    """Positive control: the gate is not simply always refusing."""
    common = _stub_stage(monkeypatch)
    config = {"agents": [_roster_row("pi"), _roster_row("omp")],
              "modes": {"swarm_convergence": {"convergence": {"max_rounds": 1}}}}
    result = common.run_stage("t407b", "a task", 0, config, {}, None, None,
                              task_dir=tmp_path / "tasks" / "t407b",
                              agents=["pi", "omp"], rounds=1, do_critique=False)
    assert result.get("error") != "control_plane_modified"
    assert result["integrity"]["control"]["ok"] is True


def test_the_stage_records_its_inputs(tmp_path, monkeypatch):
    common = _stub_stage(monkeypatch)
    (tmp_path / "adverge").mkdir(parents=True, exist_ok=True)
    (tmp_path / "adverge" / "config.json").write_text("{}\n", encoding="utf-8")
    config = {"agents": [_roster_row("pi"), _roster_row("omp")],
              "modes": {"swarm_convergence": {"convergence": {"max_rounds": 1}}}}
    result = common.run_stage("t407c", "a task", 0, config, {}, None, None,
                              base=tmp_path,
                              task_dir=tmp_path / "tasks" / "t407c",
                              agents=["pi", "omp"], rounds=1, do_critique=False)
    assert result["integrity"]["inputs"]["adverge/config.json"] == \
        ht.file_digest(tmp_path / "adverge" / "config.json")


def test_a_binary_swap_during_the_stage_withholds_the_claim(tmp_path, monkeypatch):
    calls = {"n": 0}

    def drift(*_args, **_kwargs):
        calls["n"] += 1
        digest = "a" * 64 if calls["n"] == 1 else "b" * 64
        return {"pi": {"path": "/usr/local/bin/pi", "sha256": digest, "size": 10}}

    monkeypatch.setattr(ht, "member_binaries", drift)
    common = _stub_stage(monkeypatch)
    config = {"agents": [_roster_row("pi"), _roster_row("omp")],
              "modes": {"swarm_convergence": {"convergence": {"max_rounds": 1}}}}
    result = common.run_stage("t407d", "a task", 0, config, {}, None, None,
                              task_dir=tmp_path / "tasks" / "t407d",
                              agents=["pi", "omp"], rounds=1, do_critique=False)
    assert "binary_swapped_midrun" in result["integrity"]["reasons"]
    assert result["integrity"]["binaries"]["during_run"]


# ── §3 the capture ─────────────────────────────────────────────────────────
def test_the_capture_is_bounded_and_flagged(monkeypatch):
    from adverge.phases import cli_harness

    monkeypatch.setattr(cli_harness, "STDOUT_CAP_BYTES", 1000)
    result = cli_harness._python_run(
        [sys.executable, "-c", "import sys; sys.stdout.write('x' * 50000)"],
        None, None, 30000)
    assert result["exit_code"] == 0
    assert len(result["stdout"]) == 1000
    assert result["stdout_truncated"] is True
    assert result["stderr_truncated"] is False


def test_a_short_capture_is_not_flagged_and_stdin_still_works():
    from adverge.phases import cli_harness

    result = cli_harness._python_run_stdin(
        [sys.executable, "-c", "import sys; print(sys.stdin.read().upper())"],
        None, None, 30000, "a draft")
    assert result["exit_code"] == 0
    assert result["stdout"].strip() == "A DRAFT"
    assert result["stdout_truncated"] is False


def test_a_timeout_is_still_124():
    from adverge.phases import cli_harness

    result = cli_harness._python_run(
        [sys.executable, "-c", "import time; time.sleep(30)"], None, None, 300)
    assert result["exit_code"] == 124
    assert result["timeout"] is True


# ── §4 the shipped tooling agrees ──────────────────────────────────────────
def test_the_manifest_script_checks_clean():
    proc = subprocess.run([sys.executable, "scripts/control_plane_manifest.py", "--check"],
                          cwd=str(ROOT), capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_the_audit_states_the_trust_plane():
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        import harness_purge_audit
    finally:
        sys.path.pop(0)
    report = harness_purge_audit.run()
    assert report["control"] == [], report["control"]
    assert report["control_anchor"] in ("head", "worktree")


def test_the_policy_module_is_reachable_and_total():
    """A sanity check that the import path the gates use is the shipped one."""
    assert ht.verify_control_plane.__module__ == "adverge.integrity.harness_trust"
    assert "control_plane_modified" in ht.VIOLATION_CODES
    assert "binary_swapped_midrun" in ht.VIOLATION_CODES
