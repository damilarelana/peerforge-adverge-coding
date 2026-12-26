"""PART 379 spawn spike — the coding CLI-harness path (T-SEQ-48).

The chain can only exist if a harness runs with `cwd` = a real worktree and its
edits survive. `run_harness` (the Part 9.0 lifecycle) deliberately discards its
temporary workspace, so this Part adds `cli_harness.run_in_worktree` and
`agent_spawner.spawn_cli_agent`. These tests are the spike's proof:

*   a fake `exec` script edits a file in `cwd` and the edit is visible after;
*   a fake `command` harness (the shipped schema: no `exec`, a shell string) gets
    the prompt on stdin under `/bin/sh -lc`, edits the worktree, and its edit
    survives — this is the honest second path, with `exec` still preferred;
*   the workspace is persistent (0700, never a deleted tempdir) and separate
    from the worktree;
*   a hung harness is killed by the process-group deadline, including a
    command harness that ignores its stdin (bounded by the step timeout);
*   `run_harness`'s existing tempdir behaviour is unchanged for its callers;
*   `AgentResult` carries `ok`/`error`/`spawn_mode`/`diff_stat`/`exit_code`, and
    a non-zero exit is a failure — never a silent HTTP/offline fallback.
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
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

ROOT = _repo_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adverge.phases.agent_spawner import spawn_cli_agent  # noqa: E402
from adverge.phases.cli_harness import run_harness, run_in_worktree  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    env = dict(os.environ)
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_SYSTEM"] = os.devnull
    subprocess.run(["git", "-C", str(repo), *args], check=True,
                   capture_output=True, env=env)


def make_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "t")
    (repo / "work.txt").write_text("ok\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    return repo


def make_exec(tmp_path: Path, body: str, name: str = "harness.sh") -> Path:
    script = tmp_path / name
    script.write_text("#!/bin/sh\nset -u\n" + body, encoding="utf-8")
    script.chmod(0o755)
    return script


def test_a_fake_exec_harness_edits_the_worktree_and_the_edit_survives(tmp_path):
    repo = make_repo(tmp_path)
    script = make_exec(tmp_path, 'printf "made by harness\\n" > new.txt\n'
                                'printf "edit\\n" >> work.txt\n')
    workspace = tmp_path / "task" / "workspace"
    result = run_in_worktree({"exec": ["/bin/sh", str(script)]}, "PROMPT",
                             cwd=repo, workspace_dir=workspace, timeout=10)
    assert result["exit_code"] == 0
    assert result["timeout"] is False
    assert (repo / "new.txt").read_text() == "made by harness\n"
    assert (repo / "work.txt").read_text() == "ok\nedit\n"
    # The workspace is persistent: created 0700, still there, and separate.
    assert workspace.is_dir()
    assert (workspace.stat().st_mode & 0o777) == 0o700
    assert not list(Path("/tmp").glob("pf-harness-*")), "worktree run used a tempdir"
    assert result["diff_stat"] and "work.txt" in result["diff_stat"]


def test_the_persistent_workspace_is_not_the_worktree(tmp_path):
    repo = make_repo(tmp_path)
    script = make_exec(tmp_path, 'printf "x\\n" > scratch.txt\n')
    workspace = tmp_path / "task" / "workspace"
    run_in_worktree({"exec": ["/bin/sh", str(script)]}, "P",
                    cwd=repo, workspace_dir=workspace, timeout=10)
    # The file landed in the worktree because cwd is the worktree, not the
    # workspace; the workspace is scratch the harness can use and the runner
    # keeps, never a place that receives the step's edits by accident.
    assert (repo / "scratch.txt").exists()
    assert not (workspace / "scratch.txt").exists()


def test_a_hung_harness_is_killed_by_the_process_group(tmp_path):
    repo = make_repo(tmp_path)
    script = make_exec(tmp_path, "sleep 30\n")
    started = time.monotonic()
    result = run_in_worktree({"exec": ["/bin/sh", str(script)]}, "P",
                             cwd=repo, workspace_dir=tmp_path / "ws", timeout=1)
    elapsed = time.monotonic() - started
    assert result["timeout"] is True
    assert result["exit_code"] == 124
    assert elapsed < 10, "the deadline fired late: %.1fs" % elapsed
    assert "timeout" in result["stderr"]


def test_a_timeout_also_kills_a_child_process_group(tmp_path):
    repo = make_repo(tmp_path)
    script = make_exec(tmp_path, "sleep 30 &\nsleep 30\n")
    result = run_in_worktree({"exec": ["/bin/sh", str(script)]}, "P",
                             cwd=repo, workspace_dir=tmp_path / "ws", timeout=1)
    assert result["timeout"] is True


def test_run_harness_keeps_its_tempdir_behaviour(tmp_path):
    """The legacy path still deletes its workspace; the new path never does."""
    result = run_harness({"exec": ["/bin/sh", "-c",
                                   "pwd; touch scratch; exit 0"]}, "P")
    assert result["exit_code"] == 0
    workspace = Path(result["stdout"].strip())
    assert not workspace.exists(), "run_harness must still remove its workspace"
    # And it is below the configured temp root with the documented prefix. The
    # root is read from tempfile, not assumed to be /tmp: a harness run inherits
    # TMPDIR, and a session that points it at a scratch directory would fail a
    # literal /tmp assertion while the behaviour is correct.
    assert workspace.parent == Path(tempfile.gettempdir())
    assert workspace.name.startswith("pf-harness-")


def test_spawn_cli_agent_returns_an_agent_result_with_diff_stat(tmp_path):
    repo = make_repo(tmp_path)
    script = make_exec(tmp_path, 'printf "agent line\\n" >> work.txt\n'
                                'printf "%s\\n" "$PEERFORGE_MESSAGE_PATH" > /dev/null\n')
    agent = {"id": "fake-agent", "harness": "fake",
             "exec": ["/bin/sh", str(script)]}
    result = spawn_cli_agent(agent, "step", "PROMPT", cwd=repo,
                             task_dir=tmp_path / "task", timeout=10)
    assert result.ok is True
    assert result.backend == "cli"
    assert result.error == ""
    assert result.meta["exit_code"] == 0
    assert result.meta["timeout"] is False
    assert "work.txt" in result.meta["diff_stat"]
    assert (repo / "work.txt").read_text().endswith("agent line\n")
    # W4: the chain step records a lifecycle; a started process is the effect.
    invocation = result.meta["invocation"]
    scope = tmp_path / "task" / "invocations" / invocation
    summary = json.loads((scope / "summary.json").read_text(encoding="utf-8"))
    assert summary["ok"] is True and summary["effects"] == 1
    assert (scope / "start.json").exists()


def test_spawn_cli_agent_nonzero_exit_is_a_failure_not_a_fallback(tmp_path,
                                                                 monkeypatch):
    repo = make_repo(tmp_path)
    script = make_exec(tmp_path, "printf 'boom\\n' >&2\nexit 3\n")
    # Even with the HTTP/offline switch set, the CLI path never falls back.
    monkeypatch.setenv("ADVERGE_AGENT_MODE", "http")
    result = spawn_cli_agent({"id": "f", "exec": ["/bin/sh", str(script)]},
                             "step", "P", cwd=repo, task_dir=tmp_path / "t",
                             timeout=10)
    assert result.ok is False
    assert result.backend == "cli"
    assert result.meta["exit_code"] == 3
    assert "exited 3" in result.error
    scope = tmp_path / "t" / "invocations" / result.meta["invocation"]
    summary = json.loads((scope / "summary.json").read_text(encoding="utf-8"))
    assert summary["ok"] is False and summary["reason"] == "no_effect"
    assert (scope / "handoff.json").exists()


def test_spawn_cli_agent_timeout_is_a_failure_with_the_timeout_flag(tmp_path):
    repo = make_repo(tmp_path)
    script = make_exec(tmp_path, "sleep 30\n")
    result = spawn_cli_agent({"id": "f", "exec": ["/bin/sh", str(script)]},
                             "step", "P", cwd=repo, task_dir=tmp_path / "t",
                             timeout=1)
    assert result.ok is False
    assert result.meta["timeout"] is True
    assert result.meta["exit_code"] == 124
    assert "timed out" in result.error


def test_agent_can_write_its_message_into_the_step_directory(tmp_path):
    repo = make_repo(tmp_path)
    script = make_exec(
        tmp_path,
        'printf "what I changed\\n" > "$PEERFORGE_MESSAGE_PATH"\n')
    result = spawn_cli_agent({"id": "f", "exec": ["/bin/sh", str(script)]},
                             "step", "P", cwd=repo,
                             task_dir=tmp_path / "step", timeout=10)
    assert result.ok is True
    assert (tmp_path / "step" / "message.txt").read_text() == "what I changed\n"


@pytest.mark.parametrize("agent", [
    {"id": "no-path"},
    {"id": "empty-exec", "exec": []},
    {"id": "blank-command", "command": "   "},
])
def test_an_agent_without_a_cli_harness_path_is_refused_locally(tmp_path, agent):
    repo = make_repo(tmp_path)
    # run_in_worktree keeps its precondition; the chain refuses earlier with
    # E_SEQ_INACTIVE_HARNESS when neither `exec` nor a non-empty `command` exists
    # (tested in test_part379_chain). A command-only row is a valid path.
    with pytest.raises(ValueError):
        run_in_worktree(agent, "P", cwd=repo, workspace_dir=tmp_path / "ws")


# ── the command-stdin path (shipped schema, PART 379 QA follow-up) ──────
# `adverge/config.json`, `agents.yaml`, and the documented schema declare
# `command` shell strings, not `exec` argv. These tests are the honest second
# path: /bin/sh -lc <command>, prompt on stdin, cwd = the step worktree.
def test_a_command_harness_reads_its_prompt_on_stdin_and_edits_the_worktree(tmp_path):
    repo = make_repo(tmp_path)
    script = make_exec(tmp_path, 'cat > prompt.txt\n'
                                'printf "edit via command\\n" >> work.txt\n')
    agent = {"id": "cmd", "harness": "cmd", "command": "/bin/sh %s" % script}
    workspace = tmp_path / "task" / "workspace"
    result = run_in_worktree(agent, "PROMPT-FROM-STDIN\n", cwd=repo,
                             workspace_dir=workspace, timeout=10)
    assert result["exit_code"] == 0
    assert result["timeout"] is False
    # The prompt was written to the child's stdin, verbatim.
    assert (repo / "prompt.txt").read_text() == "PROMPT-FROM-STDIN\n"
    # The harness's edit survives in the worktree, and the workspace is kept.
    assert (repo / "work.txt").read_text() == "ok\nedit via command\n"
    assert workspace.is_dir()
    assert (workspace.stat().st_mode & 0o777) == 0o700
    assert "work.txt" in result["diff_stat"]
    # Both spawn paths return the same key set — that equality is what makes the
    # swap invisible. PART 407 added the two truncation flags to that set on both
    # paths (a bounded capture that did not report itself would be a silent
    # shortening), so they are expected here rather than tolerated.
    assert set(result) == {"exit_code", "stdout", "stderr", "duration_ms",
                           "timeout", "diff_stat",
                           "stdout_truncated", "stderr_truncated", "sandbox"}


def test_spawn_cli_agent_runs_the_command_path_and_names_it(tmp_path):
    repo = make_repo(tmp_path)
    script = make_exec(tmp_path, 'cat > "$PEERFORGE_TASK_DIR/prompt.stdin"\n'
                                'printf "cmd\\n" > made-by-command.txt\n')
    command = "/bin/sh %s" % script
    result = spawn_cli_agent({"id": "cmd", "harness": "cmd",
                              "command": command},
                             "step", "STDIN-PROMPT", cwd=repo,
                             task_dir=tmp_path / "step", timeout=10)
    assert result.ok is True
    assert result.backend == "cli"
    assert result.meta["spawn_mode"] == "command"
    assert result.meta["command"] == ["/bin/sh", "-lc", command]
    assert (repo / "made-by-command.txt").read_text() == "cmd\n"
    assert (tmp_path / "step" / "prompt.stdin").read_text() == "STDIN-PROMPT"
    assert "made-by-command.txt" not in result.meta["diff_stat"]  # untracked
    assert (tmp_path / "step" / "workspace").is_dir()


def test_exec_is_preferred_when_a_row_declares_both(tmp_path):
    repo = make_repo(tmp_path)
    exec_script = make_exec(tmp_path, 'printf "exec\\n" > via-exec.txt\n',
                            name="exec-harness.sh")
    command_script = make_exec(tmp_path, 'cat > /dev/null\n'
                               'printf "command\\n" > via-command.txt\n',
                               name="command-harness.sh")
    result = spawn_cli_agent(
        {"id": "both", "harness": "both",
         "exec": ["/bin/sh", str(exec_script)],
         "command": "/bin/sh %s" % command_script},
        "step", "P", cwd=repo, task_dir=tmp_path / "step", timeout=10)
    assert result.ok is True
    assert result.meta["spawn_mode"] == "exec"
    assert result.meta["command"] == ["/bin/sh", str(exec_script)]
    assert (repo / "via-exec.txt").exists()
    assert not (repo / "via-command.txt").exists()


def test_a_command_harness_that_ignores_stdin_is_bounded_by_the_timeout(tmp_path):
    """We do not claim an interactive CLI consumes stdin; the step timeout binds."""
    repo = make_repo(tmp_path)
    script = make_exec(tmp_path, "sleep 30\n")  # never reads stdin
    started = time.monotonic()
    result = spawn_cli_agent({"id": "interactive",
                              "command": "/bin/sh %s" % script},
                             "step", "P", cwd=repo,
                             task_dir=tmp_path / "step", timeout=1)
    elapsed = time.monotonic() - started
    assert result.ok is False
    assert result.meta["timeout"] is True
    assert result.meta["exit_code"] == 124
    assert elapsed < 10, "the deadline fired late: %.1fs" % elapsed
    assert "bounded only by this timeout" in result.error


def test_the_docs_state_both_spawn_paths_and_the_stdin_limitation():
    """The shipped docs must not claim production agents have no CLI path.

    `exec` is still preferred, but the shipped `command` shape is a real path
    with the prompt on stdin, and an interactive CLI that ignores stdin is
    bounded by the step timeout rather than assumed to read it.
    """
    root = _repo_root()
    naming = (root / "docs" / "MODE_NAMING.md").read_text(encoding="utf-8")
    flat = " ".join(naming.split())  # prose wraps; the claim does not
    for phrase in ("`exec` (preferred)", "`command` (shipped schema)",
                   "stdin", "bounded by the step timeout"):
        assert phrase in flat, "docs/MODE_NAMING.md is missing %r" % phrase
    architecture = (root / "docs" / "ARCHITECTURE.md").read_text(encoding="utf-8")
    assert "/bin/sh -lc" in architecture
    assert "spawn_mode" in architecture
