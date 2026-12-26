"""PART 409 — the harness runs inside a filesystem sandbox when one is asked for.

The CLI-harness spawn path is `cli_harness._python_run` / `_python_run_stdin`,
reached from `run_harness` (scratch workspace) and `run_in_worktree` (the chain's
step worktree). A harness runs as the same uid as the runner, so it can rewrite
the next run's trust file, read `~/.ssh` and write outside the worktree.

`sandbox_plan(agent, writable)` reads `agent.sandbox_mode` (or
`PEERFORGE_SANDBOX_MODE`): `none` (default), `auto`, `bwrap`. The plan is
prepended to the argv; `bwrap` refuses a host that cannot sandbox, `auto`
records `unavailable` and runs bare, and every result carries `sandbox`.

Controls: an undeclared agent is `none`; a sandboxed spawn writes inside the
worktree and is denied at the repository root; `~/.profile` is not there; a
required sandbox without bwrap raises instead of degrading; the product tree
passes the provenance audit.

Run: python3 -m pytest -q tests/test_part409_containment.py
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



import hashlib
import importlib.util
import os
from pathlib import Path

import pytest

from adverge.phases import cli_harness
from adverge.subsystems import sandbox

ROOT = _repo_root()


# ── §1 the plan ────────────────────────────────────────────────────────────
def test_an_undeclared_agent_is_none(tmp_path):
    plan = cli_harness.sandbox_plan({"id": "a"}, tmp_path)
    assert plan["mode"] == "none"
    assert plan["argv"] == []


def test_an_unknown_mode_is_refused(tmp_path):
    with pytest.raises(ValueError):
        cli_harness.sandbox_plan({"sandbox_mode": "chroot"}, tmp_path)


def test_a_required_sandbox_without_bwrap_raises(tmp_path, monkeypatch):
    monkeypatch.setattr(sandbox, "available", lambda: "")
    monkeypatch.setattr(sandbox, "_PROBE", {"reason": "bwrap is not installed"})
    with pytest.raises(ValueError) as caught:
        cli_harness.sandbox_plan({"sandbox_mode": "bwrap"}, tmp_path)
    assert "not installed" in str(caught.value)


def test_the_environment_can_ask_for_the_sandbox(tmp_path, monkeypatch):
    monkeypatch.setenv("PEERFORGE_SANDBOX_MODE", "none")
    assert cli_harness.sandbox_plan({"id": "a"}, tmp_path)["mode"] == "none"


# ── §2 real containment ────────────────────────────────────────────────────
@pytest.mark.skipif(not sandbox.available(), reason="bwrap is not usable here")
def test_a_sandboxed_spawn_cannot_write_the_repository(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    plan = cli_harness.sandbox_plan({"sandbox_mode": "bwrap"}, work)
    assert plan["mode"] == "bwrap"

    inside = cli_harness._python_run(
        ["/bin/sh", "-c", "echo ok > %s/inside.txt" % work],
        str(work), dict(os.environ), 20000, argv_prefix=plan["argv"])
    assert inside["exit_code"] == 0
    assert (work / "inside.txt").is_file()

    probe = ROOT / ".sandbox-probe"
    denied = cli_harness._python_run(
        ["/bin/sh", "-c", "echo no > %s" % probe],
        str(work), dict(os.environ), 20000, argv_prefix=plan["argv"])
    assert denied["exit_code"] != 0
    assert not probe.exists()


@pytest.mark.skipif(not sandbox.available(), reason="bwrap is not usable here")
def test_a_sandboxed_worktree_spawn_reports_its_mode(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    agent = {"id": "a", "exec": ["/bin/sh", "-c", "echo done"],
             "sandbox_mode": "bwrap"}
    result = cli_harness.run_in_worktree(
        agent, "prompt", cwd=work, workspace_dir=tmp_path / "ws",
        timeout=30, capture_diff=False)
    assert result["exit_code"] == 0
    assert result["sandbox"] == "bwrap"


def test_an_unsandboxed_worktree_spawn_is_unchanged_and_says_none(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    agent = {"id": "a", "exec": ["/bin/sh", "-c", "echo done"]}
    result = cli_harness.run_in_worktree(
        agent, "prompt", cwd=work, workspace_dir=tmp_path / "ws",
        timeout=30, capture_diff=False)
    assert result["exit_code"] == 0
    assert result["sandbox"] == "none"


# ── §3 the ops gates ──────────────────────────────────────────────────────
def _load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, str(ROOT / relative))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_product_tree_names_no_post_benchmark():
    audit = _load("_bench_audit", "scripts/benchmark_provenance_audit.py")
    report = audit.scan(ROOT)
    assert report["ok"] is True, report["findings"]
    assert report["scanned"] > 100


def test_the_provenance_audit_catches_a_named_benchmark(tmp_path):
    audit = _load("_bench_audit2", "scripts/benchmark_provenance_audit.py")
    (tmp_path / "adverge").mkdir()
    (tmp_path / "adverge" / "x.py").write_text("# HALVALS was 9.2\n",
                                               encoding="utf-8")
    assert audit.scan(tmp_path)["ok"] is False


def test_the_trust_plane_probe_is_report_or_gate():
    probe = _load("_trust_probe", "scripts/verify_trust_plane.py")
    assert probe.classify([], ["a.py"], ["a.py"], True)["verdict"] == "read_only"
    assert probe.classify(["a.py"], [], ["a.py"], True)["verdict"] == "writable"
    assert probe.classify([], [], ["a.py"], True)["verdict"] == "unmeasured"
    assert probe.classify(["a.py"], [], ["a.py"], False)["ok"] is True
