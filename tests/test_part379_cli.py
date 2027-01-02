"""PART 379 CLI — `run --sequence`, exit codes, and the `apply` verb.

The CLI has two local operations (PART 379): `run --mode swarm_sequential`
executes the chain in-process against the operator's real repository, and
`apply <task_id>` fast-forwards the operator's branch to the chain's winner.
Everything else about `run` keeps its service-client behaviour.

T-SEQ items exercised here: 53 (apply preconditions and records), 56 (sequence
transport and CLI conflict refusals) and 59 (the task directory is the same
`tasks/` root the console reads).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
for candidate in (HERE, HERE.parent):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from part379_helpers import TASK_TEXT, git, git_env, shell  # noqa: E402

from adverge import cli  # noqa: E402


def _repo(tmp_path: Path, *, verify: bool = True) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    shell(["git", "init", "-q", "-b", "main"], root, check=True)
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "config", "user.name", "test")
    (root / ".gitignore").write_text("tasks/\n")
    (root / "work.txt").write_text("ok\n")
    script_dir = tmp_path / "scripts"
    script_dir.mkdir()
    rows = []
    for harness in ("hermes", "omp", "prime-agent"):
        script = script_dir / ("%s.sh" % harness)
        script.write_text(
            "#!/bin/sh\n"
            'printf "start %s\\n" >> "%s"\n'
            'printf "%s\\n" >> work.txt\n'
            'printf "end %s\\n" >> "%s"\n' % (
                harness, script_dir / "spawn.log", harness, harness,
                script_dir / "spawn.log"),
            encoding="utf-8")
        script.chmod(0o755)
        rows.append({"id": "%s-agent" % harness, "harness": harness,
                     "exec": ["/bin/sh", str(script), harness],
                     "api_backend": "", "api_base": ""})
    config: dict = {"schema_version": "6.5", "mode": "swarm_convergence",
                    "modes": {"swarm_sequential": {}}, "agents": rows,
                    "meta": {"max_cost_per_run": 3.0}}
    if verify:
        verifier = script_dir / "verify.sh"
        verifier.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        verifier.chmod(0o755)
        config["modes"]["swarm_sequential"]["verify_command"] = (
            "/bin/sh %s" % verifier)
    (root / "config.json").write_text(json.dumps(config), encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    return root


@pytest.fixture()
def repo(tmp_path, monkeypatch):
    root = _repo(tmp_path)
    monkeypatch.setenv("ADVERGE_CONFIG", str(root / "config.json"))
    monkeypatch.chdir(root)
    return root


def _run_cli(capsys, argv: list[str]) -> tuple[int, str]:
    code = cli.main(argv)
    captured = capsys.readouterr()
    return code, captured.out + captured.err


def _task_id(output: str) -> str:
    match = re.search(r"Chain (seq-[A-Za-z0-9._-]+):", output)
    assert match, output
    return match.group(1)


def _spawn_log(root: Path) -> list[str]:
    path = root.parent / "scripts" / "spawn.log"
    if not path.exists():
        return []
    return [line for line in path.read_text().splitlines() if line.strip()]


# ── T-SEQ-56: the sequence input and its refusals ──────────────────────
def test_run_sequence_executes_the_chain_in_order(repo, capsys):
    code, out = _run_cli(capsys, [
        "run", TASK_TEXT, "--mode", "swarm_sequential",
        "--sequence", "omp,hermes"])
    assert code == 0, out
    assert "Chain seq-" in out and "completed" in out
    starts = [line.split(" ", 1)[1] for line in _spawn_log(repo)
              if line.startswith("start ")]
    assert starts == ["omp", "hermes"], starts
    task_id = _task_id(out)
    snapshot = json.loads((repo / "tasks" / task_id / "seq.json").read_text())
    assert snapshot["sequence"] == ["omp", "hermes"]
    assert snapshot["sequence_source"] == "session"


def test_sequence_accepts_mixed_comma_and_space_tokens(repo, capsys):
    code, out = _run_cli(capsys, [
        "run", TASK_TEXT, "--mode", "swarm_sequential",
        "--sequence", "hermes,omp", "prime-agent"])
    assert code == 0, out
    snapshot = json.loads(
        (repo / "tasks" / _task_id(out) / "seq.json").read_text())
    assert snapshot["sequence"] == ["hermes", "omp", "prime-agent"]


def test_sequence_without_the_sequential_mode_is_refused(repo, capsys):
    code, out = _run_cli(capsys, ["run", TASK_TEXT, "--sequence", "hermes,omp"])
    assert code == 2, out
    assert "E_SEQ_BAD_CONFIG" in out
    assert "swarm_convergence" in out
    assert not (repo / "tasks").exists() or not list((repo / "tasks").iterdir())


def test_agents_with_the_sequential_mode_is_refused(repo, capsys):
    code, out = _run_cli(capsys, [
        "run", TASK_TEXT, "--mode", "swarm_sequential",
        "--agents", "hermes", "omp"])
    assert code == 2, out
    assert "E_SEQ_BAD_CONFIG" in out
    assert "--agents" in out


def test_an_empty_sequence_token_is_refused(repo, capsys):
    code, out = _run_cli(capsys, [
        "run", TASK_TEXT, "--mode", "swarm_sequential",
        "--sequence", "hermes,,omp"])
    assert code == 2, out
    assert "E_SEQ_BAD_CONFIG" in out


def test_a_chain_refusal_exits_two_and_a_non_completed_status_exits_one(
        repo, capsys):
    # One in-pool entry is a solo run, not a chain: a pre-spawn refusal.
    code, out = _run_cli(capsys, [
        "run", TASK_TEXT, "--mode", "swarm_sequential",
        "--sequence", "hermes"])
    assert code == 2, out
    assert "E_SEQ_USE_SOLO" in out

    # A chain that runs but changes nothing is `no_improvement`: exit 1.
    script_dir = repo.parent / "scripts"
    for harness in ("hermes", "omp"):
        script = script_dir / ("%s.sh" % harness)
        script.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        script.chmod(0o755)
    code, out = _run_cli(capsys, [
        "run", TASK_TEXT, "--mode", "swarm_sequential",
        "--sequence", "hermes,omp"])
    assert code == 1, out
    assert "no_improvement" in out


def test_no_sequence_at_all_refuses_with_e_seq_empty(repo, capsys):
    code, out = _run_cli(capsys, [
        "run", TASK_TEXT, "--mode", "swarm_sequential"])
    assert code == 2, out
    assert "E_SEQ_EMPTY" in out


# ── T-SEQ-59: one tasks root, whatever the cwd ─────────────────────────
def test_a_run_from_a_subdirectory_writes_to_the_repo_tasks_root(
        repo, monkeypatch, capsys):
    sub = repo / "subdir"
    sub.mkdir()
    monkeypatch.chdir(sub)
    code, out = _run_cli(capsys, [
        "run", TASK_TEXT, "--mode", "swarm_sequential",
        "--sequence", "hermes,omp"])
    assert code == 0, out
    task_id = _task_id(out)
    assert (repo / "tasks" / task_id / "seq.json").is_file()
    assert not (sub / "tasks").exists()
    result = json.loads(
        (repo / "tasks" / task_id / "result.json").read_text())
    assert result["mode"] == "swarm_sequential"


# ── T-SEQ-53: apply ────────────────────────────────────────────────────
def _successful_run(repo: Path, capsys) -> str:
    code, out = _run_cli(capsys, [
        "run", TASK_TEXT, "--mode", "swarm_sequential",
        "--sequence", "hermes,omp"])
    assert code == 0, out
    return _task_id(out)


def test_apply_fast_forwards_and_writes_the_record(repo, capsys):
    task_id = _successful_run(repo, capsys)
    branch_tip = git(repo, "rev-parse", "refs/heads/seq/%s" % task_id)
    code, out = _run_cli(capsys, ["apply", task_id])
    assert code == 0, out
    assert "Applied" in out
    assert git(repo, "rev-parse", "HEAD") == branch_tip
    record = json.loads(
        (repo / "tasks" / task_id / "seq" / "apply.json").read_text())
    assert record["schema_version"] == 1
    assert record["apply_method"] == "fast-forward"
    assert record["apply_commit"] == branch_tip
    assert record["kept_branch"] is True
    result = json.loads((repo / "tasks" / task_id / "result.json").read_text())
    assert result["applied_commit"] == branch_tip
    # `seq/<id>` stays: the policy default keeps it.
    assert git(repo, "rev-parse", "--verify", "refs/heads/seq/%s" % task_id)


def test_apply_json_flag_prints_the_payload(repo, capsys):
    task_id = _successful_run(repo, capsys)
    code, out = _run_cli(capsys, ["apply", task_id, "--json"])
    assert code == 0, out
    payload = json.loads(out)
    assert payload["status"] == "applied"
    assert payload["apply_method"] == "fast-forward"


def test_apply_delete_branch_removes_the_branch_and_retention_refs(repo, capsys):
    task_id = _successful_run(repo, capsys)
    code, out = _run_cli(capsys, ["apply", task_id, "--delete-branch"])
    assert code == 0, out
    assert shell(["git", "rev-parse", "--verify", "--quiet",
                  "refs/heads/seq/%s" % task_id], repo).stdout.strip() == ""
    refs = shell(["git", "for-each-ref", "--format=%(refname)",
                  "refs/seq/%s/" % task_id], repo).stdout.strip()
    assert refs == ""
    record = json.loads(
        (repo / "tasks" / task_id / "seq" / "apply.json").read_text())
    assert record["kept_branch"] is False


def test_apply_refuses_a_dirty_operator_tree(repo, capsys):
    task_id = _successful_run(repo, capsys)
    (repo / "dirty.txt").write_text("x")
    before = git(repo, "rev-parse", "HEAD")
    code, out = _run_cli(capsys, ["apply", task_id])
    assert code == 2, out
    assert "E_SEQ_DIRTY_TREE" in out
    assert git(repo, "rev-parse", "HEAD") == before


def test_apply_refuses_a_moved_operator_head(repo, capsys):
    task_id = _successful_run(repo, capsys)
    git(repo, "commit", "--allow-empty", "-qm", "operator moved")
    before = git(repo, "rev-parse", "HEAD")
    code, out = _run_cli(capsys, ["apply", task_id])
    assert code == 2, out
    assert "E_SEQ_APPLY_HEAD_MOVED" in out
    assert git(repo, "rev-parse", "HEAD") == before
    assert git(repo, "rev-parse", "--verify", "refs/heads/seq/%s" % task_id)


def test_apply_refuses_a_detached_head(repo, capsys):
    task_id = _successful_run(repo, capsys)
    git(repo, "checkout", "--detach", "HEAD")
    code, out = _run_cli(capsys, ["apply", task_id])
    assert code == 2, out
    assert "detached" in out
    assert git(repo, "rev-parse", "--verify", "refs/heads/seq/%s" % task_id)


def test_apply_refuses_a_moved_chain_tip(repo, capsys):
    task_id = _successful_run(repo, capsys)
    branch_tip = git(repo, "rev-parse", "refs/heads/seq/%s" % task_id)
    # Move the branch tip after the run: the recorded winner is no longer it.
    moved_to = git(repo, "rev-parse", branch_tip + "^")
    git(repo, "update-ref", "refs/heads/seq/%s" % task_id, moved_to)
    code, out = _run_cli(capsys, ["apply", task_id])
    assert code == 2, out
    assert "E_SEQ_GIT_VIOLATION" in out
    assert git(repo, "rev-parse", "refs/heads/seq/%s" % task_id) == moved_to


def test_apply_without_a_winner_refuses_nothing_to_apply(repo, capsys):
    code, out = _run_cli(capsys, ["apply", "task-does-not-exist"])
    assert code == 2, out
    assert "E_SEQ_NOTHING_TO_APPLY" in out


def test_the_dispatcher_mode_entry_delegates_to_the_chain(monkeypatch):
    """One implementation: the orchestrator's entry calls `runner.chain.run`."""
    from pathlib import Path as _Path

    from adverge.orchestrator import MODES

    calls = {}

    def fake_chain_run(task_id, task_description, config=None,
                       session_config=None, graph=None, cost_tracker=None,
                       *, sequence=None, repo_root=None, task_dir=None,
                       base=None):
        calls.update({"task_id": task_id, "task": task_description,
                      "mode": session_config.get("mode") if session_config else None,
                      "task_dir": task_dir, "base": base,
                      "sequence": (session_config or {}).get("sequence")})
        return {"task_id": task_id, "mode": "swarm_sequential",
                "status": "completed", "steps": [], "winner": None}

    import adverge.runner.chain as chain_mod

    monkeypatch.setattr(chain_mod, "run", fake_chain_run)
    result = MODES["swarm_sequential"](
        "task-dispatch", "do the task", {"agents": []},
        {"mode": "swarm_sequential", "sequence": ["hermes", "omp"]},
        None, None, base=_Path("/tmp/base"), task_dir=_Path("/tmp/base/task"))
    assert result["mode"] == "swarm_sequential"
    assert calls["mode"] == "swarm_sequential"
    assert calls["sequence"] == ["hermes", "omp"]
    assert str(calls["base"]) == "/tmp/base"
    assert str(calls["task_dir"]) == "/tmp/base/task"


# ── the parser exposes the flags the plan names ────────────────────────
def test_parser_exposes_sequence_and_apply_flags():
    parser = cli.build_parser()
    run = parser.parse_args(["run", "task", "--mode", "swarm_sequential",
                             "--sequence", "a,b", "c"])
    assert run.sequence == ["a,b", "c"]
    apply_args = parser.parse_args(["apply", "task-1", "--delete-branch",
                                    "--json"])
    assert apply_args.task_id == "task-1"
    assert apply_args.delete_branch is True
    assert apply_args.json is True
    # The two branch flags are mutually exclusive.
    with pytest.raises(SystemExit):
        parser.parse_args(["apply", "task-1", "--keep-branch",
                           "--delete-branch"])


def test_run_wait_is_an_additive_flag():
    from adverge.cli import build_parser

    args = build_parser().parse_args(["run", "task", "--wait"])
    assert args.wait is True
    args = build_parser().parse_args(["run", "task"])
    assert args.wait is False


def test_a_silent_harness_is_killed_by_the_stall_watchdog():
    from adverge.phases.cli_harness import _python_run

    started = __import__("time").monotonic()
    result = _python_run(["/bin/sh", "-c", "sleep 3"], None, None, 5000,
                         stall_ms=500)
    elapsed = __import__("time").monotonic() - started
    assert result["stalled"] is True
    assert result["timeout"] is False
    assert result["exit_code"] == 124
    assert elapsed < 2.0, elapsed
