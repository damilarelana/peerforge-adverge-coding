"""PART 379 chain behaviour — validation, substrate, decisions, records.

Every test uses a real git repository in `tmp_path` and fake CLI harnesses
(`tests/part379_helpers.py`); a configured shell verifier supplies the pass/fail
signal. No model or network is involved. Both documented spawn paths are
exercised: `exec` (the argv carries the prompt as its last argument, preferred)
and `command` (the shipped schema: `/bin/sh -lc`, prompt on stdin).

The T-SEQ items exercised here are the coding-applicable subset of the plan's
acceptance list: 03, 05, 06, 07, 08, 09, 10, 11, 12, 17, 20, 23, 24, 25, 26,
28, 29, 34, 36, 40, 42, 43, 44, 49, 51, 52 (the spawn spike is 48, the CLI is
56/59 and apply is 53, in their own modules).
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
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
for candidate in (HERE, HERE.parent):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from part379_helpers import (Repo, TASK_TEXT, assert_refused, git,  # noqa: E402
                             make_repo, make_script, shell)
from adverge.runner import chain as chain_mod  # noqa: E402
from adverge.runner import handoff  # noqa: E402


def _rewrite_agents(repo: Repo, mutate) -> None:
    path = repo.root / "agents.json"
    rows = json.loads(json.dumps(repo.config["agents"]))
    mutate(rows)
    path.write_text(json.dumps({"agents": rows}), encoding="utf-8")
    repo.config["agents"] = rows
    git(repo.root, "add", "-A")
    git(repo.root, "commit", "-qm", "agents edit")


def _row_as_command(repo: Repo, index: int, scenario: dict) -> None:
    """Turn one fake `exec` row into the shipped `command` shape.

    The row loses `exec` and gains a `command` shell string; its script is
    rebuilt to drain the prompt from stdin, which is where the command path
    puts it. Configuration is committed because the chain refuses a dirty
    operator tree.
    """
    rows = json.loads(json.dumps(repo.config["agents"]))
    harness = rows[index]["harness"]
    script = make_script(repo.script_dir / ("%s.sh" % harness), harness,
                         scenario, repo.script_dir)
    rows[index].pop("exec", None)
    rows[index]["command"] = "/bin/sh %s %s" % (script, harness)

    def mutate(current):
        current[index] = rows[index]

    _rewrite_agents(repo, mutate)


# ── the frozen vocabularies ─────────────────────────────────────────────
def test_error_code_vocabulary_is_the_24_from_the_plan_plus_the_prohibition():
    """§367.20 added one code, and the vocabulary stays closed.

    The plan's 24 are unchanged; `E_SEQ_PROHIBITED_HARNESS` is the refusal the
    chain needed and did not have — a chain edits a real worktree, so a roster
    entry naming an excluded vendor must fail there as it fails in the mode pool.
    """
    assert len(chain_mod.ERROR_CODES) == 25
    assert len(set(chain_mod.ERROR_CODES)) == 25
    assert "E_SEQ_PROHIBITED_HARNESS" in chain_mod.ERROR_CODES
    assert "E_SEQ_SKIPPED" not in chain_mod.ERROR_CODES
    assert chain_mod.STATUSES == ("completed", "no_lift", "no_improvement",
                                  "skipped", "aborted", "failed", "interrupted")
    assert set(chain_mod.DECISIONS) == {"accepted", "rejected_regression",
                                        "no_change", "failed", "skipped"}
    assert set(chain_mod.LIFTS) == {"improved", "regressed", "flat", "unknown",
                                    "no_change", "skipped", "failed"}
    assert chain_mod.STOP_REASONS == (
        "stop_rule", "regression_abort", "commit_failed", "git_violation",
        "operator_moved", "chain_timeout", "worktree_failed", "budget",
        "step_budget", "cancelled", "health_skipped", "stale",
        "contract_invalid", None)


def test_exit_code_mapping():
    assert chain_mod.exit_code({"status": "completed"}) == 0
    assert chain_mod.exit_code({"status": "failed"}) == 2
    for status in ("no_lift", "no_improvement", "skipped", "aborted",
                   "interrupted"):
        assert chain_mod.exit_code({"status": status}) == 1


# ── T-SEQ-03: length and pool refusals ──────────────────────────────────
def test_single_entry_sequence_refuses_use_solo(tmp_path):
    repo = make_repo(tmp_path)
    result = repo.run(sequence=["hermes"])
    assert_refused(result, "E_SEQ_USE_SOLO")
    assert repo.branch() is None
    assert repo.started() == []
    assert not (repo.path() / "seq.json").exists()


def test_one_harness_pool_refuses_pool_too_small(tmp_path):
    repo = make_repo(tmp_path, harnesses=("hermes",))
    result = repo.run(sequence=["hermes", "omp"])
    assert_refused(result, "E_SEQ_POOL_TOO_SMALL")
    assert result["pool_size"] == 1
    assert result["error"]["pool"] == ["hermes"]


def test_empty_sequence_refuses_e_seq_empty(tmp_path):
    repo = make_repo(tmp_path)
    result = repo.run(sequence=[])
    assert_refused(result, "E_SEQ_EMPTY")


def test_sequence_longer_than_max_steps_refuses_too_long(tmp_path):
    repo = make_repo(tmp_path)
    result = repo.run(sequence=["hermes", "omp", "prime-agent"],
                      modes={"max_steps": 2})
    assert_refused(result, "E_SEQ_TOO_LONG")
    assert repo.started() == []


def test_max_steps_above_pool_is_clamped_not_refused(tmp_path):
    repo = make_repo(tmp_path, harnesses=("hermes", "omp"),
                     scenarios={"hermes": {"append": ["DONE"]},
                                "omp": {"append": ["DONE"]}})
    result = repo.run(sequence=["hermes", "omp"], modes={"max_steps": 99})
    assert result["status"] == "completed", result
    assert result["spawned_harnesses"] == 2
    snapshot = json.loads((repo.path() / "seq.json").read_text())
    assert snapshot["max_steps_effective"] == 2  # clamped to the pool, not refused


def test_omitted_max_steps_is_the_resolved_sequence_length(tmp_path):
    repo = make_repo(tmp_path, harnesses=("hermes", "omp", "prime-agent"),
                     scenarios={"hermes": {"append": ["DONE"]},
                                "omp": {"append": ["DONE"]}})
    result = repo.run(sequence=["hermes", "omp"])
    snapshot = json.loads((repo.path() / "seq.json").read_text())
    assert snapshot["max_steps"] is None
    assert snapshot["max_steps_effective"] == 2
    assert result["status"] == "completed"


# ── T-SEQ-17: duplicates ────────────────────────────────────────────────
def test_duplicate_by_agent_id_then_harness_refuses(tmp_path):
    repo = make_repo(tmp_path)
    result = repo.run(sequence=["hermes-agent", "hermes"])
    assert_refused(result, "E_SEQ_DUPLICATE_HARNESS")
    assert result["error"]["first_position"] == 1
    assert result["error"]["attempted_position"] == 2
    assert repo.started() == []


def test_a_distinct_harness_sequence_is_legal(tmp_path):
    repo = make_repo(tmp_path, scenarios={"hermes": {"append": ["DONE"]},
                                          "omp": {"append": ["DONE"]}})
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "completed", result
    assert result["spawned_harnesses"] == 2


def test_unknown_and_inactive_entries_are_named(tmp_path):
    repo = make_repo(tmp_path)
    unknown = repo.run(sequence=["hermes", "not-a-harness"])
    assert_refused(unknown, "E_SEQ_UNKNOWN_AGENT")
    assert unknown["error"]["entry"] == "not-a-harness"
    # A roster row with neither `exec` nor `command` is a member but not active:
    # the shipped `command` form has a spawn path, a bare row does not.
    _rewrite_agents(repo, lambda rows: rows[1].pop("exec", None))
    inactive = repo.run(sequence=["hermes", "omp"])
    assert_refused(inactive, "E_SEQ_INACTIVE_HARNESS")
    assert inactive["error"]["reason"] == "no_exec_or_command"
    assert repo.started() == []


def test_an_empty_or_blank_command_is_not_a_spawn_path(tmp_path):
    """Only a non-empty `command` string is the second CLI-harness path."""
    repo = make_repo(tmp_path)

    def blank(rows):
        rows[1].pop("exec", None)
        rows[1]["command"] = "   "

    _rewrite_agents(repo, blank)
    result = repo.run(sequence=["hermes", "omp"])
    assert_refused(result, "E_SEQ_INACTIVE_HARNESS")
    assert result["error"]["reason"] == "no_exec_or_command"
    assert repo.started() == []


# ── T-SEQ-48b: the command-stdin path is a real chain spawn ─────────────
def test_command_only_harnesses_run_a_chain_and_the_runner_commits_it(tmp_path):
    """The shipped config shape (no `exec`, a `command` string) runs the mode.

    Regression for the QA finding: `_compute_pool` used to require `exec`, so
    the documented/shipped `command` rows made `swarm_sequential` refuse
    `E_SEQ_POOL_TOO_SMALL` on a real install. A command-only pool is an active
    pool; the prompt goes to stdin; the edit is committed.
    """
    import hashlib

    repo = make_repo(tmp_path, harnesses=("hermes", "omp"), spawn="command",
                     scenarios={
                         # The fake command appends its stdin to a file in the
                         # step worktree (cwd), then edits it further.
                         "hermes": {"append": ["FROM-COMMAND-1"],
                                    "stdin_append": "work.txt"},
                         "omp": {"append": ["FROM-COMMAND-2"]},
                     })
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "completed", result
    assert result["spawned_harnesses"] == 2
    first, second = result["steps"]
    assert first["spawn_mode"] == "command"
    assert second["spawn_mode"] == "command"
    # The harness received the exact prompt the runner recorded, on stdin.
    sent = repo.prompt("hermes")
    assert TASK_TEXT in sent
    assert hashlib.sha256(sent.encode("utf-8")).hexdigest() == \
        first["prompt_sha256"]
    # It edited the worktree and the runner committed that edit.
    assert first["decision"] == "accepted"
    committed = repo.git("show", first["commit"] + ":work.txt")
    assert "FROM-COMMAND-1" in committed
    # The prompt travelled on stdin into a worktree file and was committed.
    assert TASK_TEXT in committed
    # Health and the launch snapshot both name the path that can spawn.
    assert first["health"]["spawn_mode"] == "command"
    snapshot = json.loads((repo.path() / "seq.json").read_text())
    assert snapshot["pool_size"] == 2
    assert [entry["spawn_mode"] for entry in snapshot["active_pool"]] == \
        ["command", "command"]
    assert all(entry["exec"] == [] for entry in snapshot["active_pool"])


def test_the_pool_mixes_exec_and_command_rows_and_each_step_says_which(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["BY-EXEC"]},
        "omp": {"append": ["BY-COMMAND"]},
    })
    # hermes keeps its exec argv; omp becomes the shipped command shape.
    _row_as_command(repo, 1, {"message": "changed work.txt for omp",
                              "append": ["BY-COMMAND"], "stdin": True})
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "completed", result
    assert [step["spawn_mode"] for step in result["steps"]] == ["exec", "command"]
    snapshot = json.loads((repo.path() / "seq.json").read_text())
    entries = {entry["harness"]: entry for entry in snapshot["active_pool"]}
    assert entries["hermes"]["spawn_mode"] == "exec"
    assert entries["hermes"]["exec"]
    assert entries["omp"]["spawn_mode"] == "command"
    assert "BY-COMMAND" in repo.git("show", result["steps"][1]["commit"] + ":work.txt")


# ── T-SEQ-05 / 06 / 07 / 20: spawn order, prompts, handoff ─────────────
def test_three_step_sequence_spawns_three_agents_in_order_one_at_a_time(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["ONE"]},
        "omp": {"append": ["TWO"]},
        "prime-agent": {"append": ["THREE"]},
    })
    result = repo.run(sequence=["prime-agent", "hermes", "omp"])
    assert result["status"] == "completed", result
    assert result["spawned_harnesses"] == 3
    # Order is the sequence, not roster order (roster is hermes, omp, prime).
    assert repo.started() == ["prime-agent", "hermes", "omp"]
    # One at a time: every start is followed by its end before the next start.
    log = repo.spawn_log()
    assert log[0].startswith("start prime-agent")
    assert log[1].startswith("end prime-agent")
    assert log[2].startswith("start hermes")
    assert [step["n"] for step in result["steps"]] == [1, 2, 3]
    # The exec path is unchanged and every step record says which path ran.
    assert [step["spawn_mode"] for step in result["steps"]] == \
        ["exec", "exec", "exec"]
    snapshot = json.loads((repo.path() / "seq.json").read_text())
    assert snapshot["sequence"] == ["prime-agent", "hermes", "omp"]
    assert [entry["spawn_mode"] for entry in snapshot["active_pool"]] == \
        ["exec", "exec", "exec"]


def test_step_one_prompt_is_the_verbatim_task_plus_the_system_prompt(tmp_path):
    repo = make_repo(tmp_path, scenarios={"hermes": {"append": ["DONE"]},
                                          "omp": {"append": ["DONE"]}})
    repo.run(sequence=["hermes", "omp"])
    prompt = repo.prompt("hermes")
    assert prompt.endswith(TASK_TEXT)
    assert "Do not run state-changing git" in prompt
    assert "message.txt" in prompt
    # The no-git rule is in the system prompt prefix, not written into the task.
    head, _sep, tail = prompt.partition(TASK_TEXT)
    assert head.startswith("You are executing one step of a swarm-sequential chain")


def test_step_two_prompt_carries_the_handoff_facts(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"]},
        "omp": {"append": ["DONE"]},
    })
    result = repo.run(sequence=["hermes", "omp"])
    step1_commit = result["steps"][0]["commit"]
    prompt = repo.prompt("omp")
    assert "Previous step" in prompt and "hermes" in prompt
    assert "accepted" in prompt
    assert step1_commit in prompt, "the prior commit sha must be named"
    assert "Previous step outcome: accepted." in prompt
    assert "unverified" in prompt or "passed" in prompt
    # No invented artifact: the expectations ref/hash are the recorded ones.
    assert result["expectations_sha256"] in prompt


def test_step_two_worktree_contains_step_one_committed_file(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"]},
        "omp": {"read_work": "$SCRIPT_DIR/omp.saw"},
    })
    seen = str(repo.script_dir / "omp.saw")
    repo.config["agents"][1]["exec"][-1] = "omp"
    # Rebuild omp's scenario with the absolute observation path after the repo
    # fixture created the config: rewrite the script in place.
    script = Path(repo.config["agents"][1]["exec"][1])
    body = script.read_text().replace("$SCRIPT_DIR/omp.saw", seen)
    script.write_text(body, encoding="utf-8")
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "completed", result
    observed = Path(seen)
    assert observed.is_file()
    assert "DONE" in observed.read_text(), "step 2 must see step 1's committed edit"


# ── T-SEQ-08 / 09 / 29: substrate guards, branch, worktrees ────────────
def test_dirty_operator_tree_refuses_before_any_branch_or_worktree(tmp_path):
    repo = make_repo(tmp_path)
    (repo.root / "uncommitted.txt").write_text("dirty\n")
    result = repo.run(sequence=["hermes", "omp"])
    assert_refused(result, "E_SEQ_DIRTY_TREE")
    assert result["error"]["paths"] == ["uncommitted.txt"]
    assert repo.branch() is None
    assert not list((repo.path() / "seq").glob("*/tree")) if (repo.path() / "seq").is_dir() else True
    assert repo.started() == []


def test_the_chain_branch_is_created_once_and_reused_is_refused(tmp_path):
    repo = make_repo(tmp_path, scenarios={"hermes": {"append": ["DONE"]},
                                          "omp": {"append": ["DONE"]}})
    first = repo.run(sequence=["hermes", "omp"])
    assert first["status"] == "completed", first
    assert repo.branch() is not None
    tip = repo.branch()
    second = repo.run(sequence=["hermes", "omp"])
    assert_refused(second, "E_SEQ_BRANCH_EXISTS")
    assert repo.branch() == tip, "a second launch never resets or forces the branch"


def test_operator_branch_and_head_never_move(tmp_path):
    repo = make_repo(tmp_path, scenarios={"hermes": {"append": ["DONE"]},
                                          "omp": {"append": ["DONE"]}})
    before = repo.git("rev-parse", "HEAD")
    branch_before = repo.git("rev-parse", "--abbrev-ref", "HEAD")
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "completed", result
    assert repo.git("rev-parse", "HEAD") == before
    assert repo.git("rev-parse", "--abbrev-ref", "HEAD") == branch_before
    worktrees = [step["worktree_path"] for step in result["steps"]]
    assert len(set(worktrees)) == 2
    for path in worktrees:
        assert not Path(path).exists(), "a normal exit removes the step worktree"


def test_a_chain_timeout_aborts_removes_worktrees_and_keeps_the_tip(tmp_path):
    repo = make_repo(tmp_path, scenarios={"hermes": {"append": ["DONE"]},
                                          "omp": {"append": ["DONE"]}})
    operator_head = repo.git("rev-parse", "HEAD")
    result = repo.run(sequence=["hermes", "omp"],
                      modes={"chain_timeout_s": 0.000001})
    assert result["status"] == "aborted", result
    assert result["stop_reason"] == "chain_timeout"
    assert repo.branch() == operator_head, "no step committed before the clock expired"
    seq_dir = repo.path() / "seq"
    assert not list(seq_dir.glob("*/tree")) if seq_dir.is_dir() else True
    assert repo.started() == []


def test_a_preserved_worktree_makes_the_next_launch_stale(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"leave_env": True},
        "omp": {"append": ["DONE"]}})
    # A denied path refuses the commit and preserves the worktree for evidence.
    first = repo.run(sequence=["hermes", "omp"])
    assert first["code"] == "E_SEQ_COMMIT_FAILED", first
    assert first.get("preserved_worktrees")
    stale_path = repo.path() / "seq" / "stale.json"
    second = repo.run(sequence=["hermes", "omp"])
    assert stale_path.is_file(), "the next launch records what it found"
    assert second["code"] == "E_SEQ_STALE_RUN"
    assert second["status"] == "interrupted"
    assert second["stop_reason"] == "stale"
    payload = json.loads(stale_path.read_text())
    assert "git worktree remove --force" in payload["cleanup"]


# ── T-SEQ-10 / 51: commit only the step pathspec, from a cleared index ──
def test_the_commit_contains_only_the_source_file_not_the_run_artifact(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"], "artifact": True},
        "omp": {"append": ["DONE"]}})
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "completed", result
    step1 = result["steps"][0]
    assert step1["commit"], step1
    committed = repo.git("show", "--name-only", "--format=", step1["commit"]).split()
    assert committed == ["work.txt"], committed
    assert "tasks/task-1/run-artifact.txt" not in committed


def test_a_denied_path_refuses_the_commit_and_preserves_the_worktree(tmp_path):
    repo = make_repo(tmp_path, scenarios={"hermes": {"append": ["DONE"],
                                                     "leave_env": True},
                                          "omp": {"append": ["DONE"]}})
    operator_head = repo.git("rev-parse", "HEAD")
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "aborted", result
    assert result["code"] == "E_SEQ_COMMIT_FAILED"
    assert result["error"]["reason"] == "deny_paths"
    assert result["error"]["path"] == ".env"
    assert result["steps"][0]["decision"] == "failed"
    assert repo.branch() in (None, operator_head), (
        "no tip movement on a refused commit")


def test_an_agent_staged_path_cannot_ride_into_the_runners_commit(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"deny_stage": True},
        "omp": {"append": ["DONE"]},
    })
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "completed", result
    step1 = result["steps"][0]
    assert step1["staged_paths"] == ["work.txt"], step1["staged_paths"]
    committed = repo.git("show", "--name-only", "--format=", step1["commit"]).split()
    assert committed == ["work.txt"], committed
    assert ".env" not in committed


def test_a_symlink_escaping_the_worktree_is_never_staged(tmp_path):
    repo = make_repo(tmp_path, scenarios={"hermes": {"symlink_escape": True},
                                          "omp": {"append": ["DONE"]}})
    result = repo.run(sequence=["hermes", "omp"])
    assert result["code"] == "E_SEQ_COMMIT_FAILED", result
    assert result["error"]["reason"] == "symlink_escape"


# ── T-SEQ-11 / 12 / 26: regression policies, kept steps, winner ────────
def test_a_regression_with_revert_keeps_the_tip_and_a_retention_ref(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"]},
        "omp": {"append": ["FAILVERIFY"]},
    })
    result = repo.run(sequence=["hermes", "omp"], modes={"on_regression": "revert"})
    assert result["status"] == "completed", result
    step1, step2 = result["steps"]
    assert step1["decision"] == "accepted"
    assert step2["decision"] == "rejected_regression"
    assert step2["kept_at_head"] is False
    assert repo.branch() == step1["commit"], "the tip stays at the last accepted commit"
    assert repo.ref("refs/seq/task-1/step-2") == step2["commit"], (
        "the rejected candidate is retained by its step ref")
    assert result["promoted"]["step"] == 1
    assert result["promoted"]["commit"] == repo.branch()


def test_a_regression_with_keep_advances_the_tip_and_wins(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"]},
        "omp": {"append": ["FAILVERIFY"]},
        "prime-agent": {"append": ["DONE"]},
    })
    result = repo.run(sequence=["hermes", "omp", "prime-agent"],
                      modes={"on_regression": "keep"})
    step1, step2, step3 = result["steps"]
    assert step2["decision"] == "rejected_regression"
    assert step2["kept_at_head"] is True
    assert repo.branch() in (step2["commit"], step3["commit"])
    # The next prompt is told the predecessor regressed and was kept.
    assert "rejected (kept)" in repo.prompt("prime-agent")
    assert result["promoted"]["step"] in (2, 3)


def test_a_reverted_final_step_leaves_the_previous_step_as_winner(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"]},
        "omp": {"append": ["FAILVERIFY"]},
        "prime-agent": {"append": ["FAILVERIFY"]},
    })
    result = repo.run(sequence=["hermes", "omp", "prime-agent"])
    assert result["status"] == "completed", result
    assert result["promoted"]["step"] == 1
    assert result["promoted"]["commit"] == repo.branch()


# ── T-SEQ-23: step errors ───────────────────────────────────────────────
def test_a_step_error_with_skip_discards_the_step_and_continues(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"]},
        "omp": {"append": ["DONE"], "exit": 1},
        "prime-agent": {"append": ["DONE"]},
    })
    result = repo.run(sequence=["hermes", "omp", "prime-agent"],
                      modes={"on_step_error": "skip"})
    assert result["status"] == "completed", result
    assert [step["decision"] for step in result["steps"]] == [
        "accepted", "failed", "accepted"]
    assert result["steps"][1]["error"]["exit"] == 1
    assert result["steps"][1]["commit"] is None
    assert repo.started() == ["hermes", "omp", "prime-agent"]
    # The failed step's worktree is discarded, not preserved.
    seq_dir = repo.path() / "seq"
    assert not list(seq_dir.glob("step-2-omp/tree")) if seq_dir.is_dir() else True


def test_a_step_error_with_abort_stops_the_chain(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"]},
        "omp": {"append": ["DONE"], "exit": 2},
    })
    result = repo.run(sequence=["hermes", "omp"],
                      modes={"on_step_error": "abort"})
    assert result["status"] == "aborted", result
    assert repo.started() == ["hermes", "omp"]
    assert result["steps"][-1]["decision"] == "failed"


# ── T-SEQ-24: the runner owns the commit ────────────────────────────────
def test_an_agent_commit_is_a_git_violation_and_is_retained(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"], "commit": True},
        "omp": {"append": ["DONE"]},
    })
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "aborted", result
    assert result["code"] == "E_SEQ_GIT_VIOLATION"
    assert result["error"]["kind"] == "agent_commit"
    assert result["stop_reason"] == "git_violation"
    # No accepted work existed, so the pre-work branch is abandoned; the
    # agent's commit survives at the violation ref, which is the evidence.
    assert repo.branch() is None
    violation = repo.ref("refs/seq/task-1/violation-step-1")
    assert violation, "the agent's commit is retained for evidence"
    assert repo.started() == ["hermes"], "the chain stops at the violation"


# ── T-SEQ-25: no change ─────────────────────────────────────────────────
def test_an_empty_pathspec_is_no_change_and_the_chain_continues(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"noop": True},
        "omp": {"append": ["DONE"]},
        "prime-agent": {"append": ["DONE"]},
    })
    result = repo.run(sequence=["hermes", "omp", "prime-agent"])
    assert result["status"] == "completed", result
    step1 = result["steps"][0]
    assert step1["decision"] == "no_change"
    assert step1["commit"] is None
    assert step1["lift"] == "no_change"
    assert repo.branch() == result["steps"][2]["commit"]
    # The next handoff says explicitly that there was no change.
    assert "Previous step outcome: no_change." in repo.prompt("omp")


# ── T-SEQ-34: baseline verify ───────────────────────────────────────────
def test_the_baseline_verify_runs_before_step_one_and_drives_lift(tmp_path):
    repo = make_repo(tmp_path, harnesses=("hermes", "omp"), verify=None,
                     extra_files={"work.txt": "BASEFAIL\n"},
                     scenarios={"hermes": {"create": ["DONE\n"]},
                                "omp": {"append": ["DONE"]}})
    repo.config["agents"][0]["exec"][-1] = "hermes"
    # Rewrite hermes to replace work.txt with a passing state.
    hermes_script = Path(repo.config["agents"][0]["exec"][1])
    hermes_script.write_text(
        "#!/bin/sh\n"
        "last=\"\"\nfor a in \"$@\"; do last=\"$a\"; done\n"
        'printf "%%s" "$last" > "%s"\n' % (repo.script_dir / "hermes.prompt")
        + 'printf "DONE\\n" > work.txt\n'
        + 'printf "start hermes\\n" >> "%s"\n' % (repo.script_dir / "spawn.log")
        + 'printf "end hermes\\n" >> "%s"\n' % (repo.script_dir / "spawn.log"),
        encoding="utf-8")
    hermes_script.chmod(0o755)
    verify_script = tmp_path / "verify.py.sh"
    verify_script.write_text(
        "#!/bin/sh\n"
        "if grep -q BASEFAIL work.txt 2>/dev/null; then\n"
        '  printf \'%s\\n\' \'{"passed": false, "exit": 1, '
        '\"checks\": {\"target\": \"fail\"}, '
        '\"failing_tests\": [\"tests/test_target.py::test_target\"]}\'\n'
        "  exit 1\n"
        "fi\n"
        'printf \'%s\\n\' \'{"passed": true, "exit": 0, '
        '\"checks\": {\"target\": \"pass\"}, \"failing_tests\": []}\'\n'
        "exit 0\n", encoding="utf-8")
    verify_script.chmod(0o755)
    result = repo.run(sequence=["hermes", "omp"],
                      verify_command="/bin/sh %s" % verify_script)
    baseline = json.loads((repo.path() / "seq" / "baseline.json").read_text())
    assert baseline["commit"] == result["base_commit"]
    assert baseline["report"]["passed"] is False, baseline
    assert result["steps"][0]["lift"] == "improved"
    assert result["steps"][0]["decision"] == "accepted"


# ── T-SEQ-36: contract pin ──────────────────────────────────────────────
def test_an_edited_contract_in_the_worktree_never_changes_the_next_prompt(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"edit_contract": True},
        "omp": {"append": ["DONE"]},
    })
    pinned_sha = handoff.pinned_sha256()[0]
    result = repo.run(sequence=["hermes", "omp"])
    assert result["contract_sha256"] == pinned_sha
    assert result["steps"][0]["contract_sha256"] == pinned_sha
    assert result["steps"][0]["decision"] == "no_change"
    # The worktree copy cannot be committed by the runner.
    if result["steps"][1]["commit"]:
        committed = repo.git("show", "--name-only", "--format=",
                             result["steps"][1]["commit"]).split()
        assert "adverge/contracts/sequential_handoff.md" not in committed
    assert "tampered" not in repo.prompt("omp")


# ── T-SEQ-40: expectations immutability ────────────────────────────────
def _expectations_repo(tmp_path, mode):
    repo = make_repo(tmp_path, harnesses=("hermes", "omp"), verify=None,
                     scenarios={"hermes": {"append": ["DONE"]},
                                "omp": {"append": ["DONE"]}},
                     extra_files={
        # The expectations artifact is a run input, not a tracked source file:
        # editing it must not dirty the operator tree (which would be caught as
        # E_SEQ_DIRTY_TREE before the expectations hash is compared).
        ".gitignore": "tasks/\nexpectations.json\n",
        "expectations.json": json.dumps({"acceptance": ["suite"],
                                         "non_regression": ["suite"]}),
    })
    verifier = tmp_path / "verify-expectations.sh"
    verifier.write_text(
        "#!/bin/sh\n"
        'printf \'%s\\n\' \'{"passed": true, "exit": 0, '
        '\"checks\": {\"suite\": \"pass\"}, \"failing_tests\": []}\'\n'
        "exit 0\n", encoding="utf-8")
    verifier.chmod(0o755)
    repo.verifier = verifier
    path = repo.root / "expectations.json"
    # The step edits the *operator's* artifact by absolute path, so the
    # launch-time hash is what the next boundary compares.
    repo.config["agents"][0]["exec"][-1] = "hermes"
    script = Path(repo.config["agents"][0]["exec"][1])
    script.write_text(
        "#!/bin/sh\n"
        "last=\"\"\nfor a in \"$@\"; do last=\"$a\"; done\n"
        'printf "%%s" "$last" > "%s"\n' % (repo.script_dir / "hermes.prompt")
        + 'printf "{\\"acceptance\\": [\\"suite\\"], \\"changed\\": true}\\n" > %s\n'
        % str(path)
        + 'printf "start hermes\\n" >> "%s"\n' % (repo.script_dir / "spawn.log")
        + 'printf "end hermes\\n" >> "%s"\n' % (repo.script_dir / "spawn.log"),
        encoding="utf-8")
    script.chmod(0o755)
    return repo


def test_a_changed_expectations_artifact_in_immutable_mode_aborts(tmp_path):
    repo = _expectations_repo(tmp_path, "immutable")
    result = repo.run(sequence=["hermes", "omp"],
                      modes={"expectations": "expectations.json",
                             "expectations_mode": "immutable"})
    assert result["status"] == "aborted", result
    assert result["code"] == "E_SEQ_EXPECTATIONS_CHANGED"
    assert repo.started() == ["hermes"], "the change is caught at the next boundary"


def test_a_changed_expectations_artifact_in_baseline_mode_is_recorded(tmp_path):
    repo = _expectations_repo(tmp_path, "baseline")
    result = repo.run(sequence=["hermes", "omp"],
                      modes={"expectations": "expectations.json",
                             "expectations_mode": "baseline"})
    assert result["expectations_modified"] is True, result
    assert "expectations_modified" in json.dumps(
        json.loads((repo.path() / "seq.json").read_text()))
    assert result["status"] == "completed", result


# ── T-SEQ-42 / 43 / 44: chain clock, all-skipped, operator movement ────
def test_every_step_health_skipped_is_status_skipped(tmp_path):
    repo = make_repo(tmp_path, harnesses=("hermes", "omp"),
                     verify="plain",
                     scenarios={"hermes": {"append": ["DONE"]},
                                "omp": {"append": ["DONE"]}})
    for row in repo.config["agents"]:
        row["health_check"] = "exit 1"
    result = repo.run(sequence=["hermes", "omp"],
                      modes={"on_unhealthy_at_launch": "skip"})
    assert result["status"] == "skipped", result
    assert result["stop_reason"] == "health_skipped"
    assert result["spawned_harnesses"] == 0
    assert result["skipped_harnesses"] == 2
    assert [step["decision"] for step in result["steps"]] == ["skipped", "skipped"]
    assert repo.branch() == result["base_commit"]
    assert repo.started() == []


def test_a_mid_run_unhealthy_harness_is_skipped(tmp_path):
    repo = make_repo(tmp_path, harnesses=("hermes", "omp", "prime-agent"),
                     scenarios={"hermes": {"append": ["DONE"]},
                                "prime-agent": {"append": ["DONE"]}})
    # hermes is healthy; omp's health command passes at launch but the file it
    # checks disappears after step 1 — a change of health, not of config.
    state = tmp_path / "omp-healthy"
    state.write_text("ok\n")
    for row in repo.config["agents"]:
        if row["harness"] == "omp":
            row["health_check"] = "test -f %s" % state
        if row["harness"] == "hermes":
            row["exec"] = [row["exec"][0], row["exec"][1], "hermes"]
    # hermes removes the marker on the operator's tree; step 2 sees omp unhealthy.
    hermes_script = Path(repo.config["agents"][0]["exec"][1])
    hermes_script.write_text(
        "#!/bin/sh\n"
        "last=\"\"\nfor a in \"$@\"; do last=\"$a\"; done\n"
        'printf "%%s" "$last" > "%s"\n' % (repo.script_dir / "hermes.prompt")
        + 'printf "DONE\\n" >> work.txt\n'
        + 'rm -f %s\n' % state
        + 'printf "start hermes\\n" >> "%s"\n' % (repo.script_dir / "spawn.log")
        + 'printf "end hermes\\n" >> "%s"\n' % (repo.script_dir / "spawn.log"),
        encoding="utf-8")
    hermes_script.chmod(0o755)
    result = repo.run(sequence=["hermes", "omp", "prime-agent"],
                      modes={"on_unhealthy": "skip"})
    decisions = [step["decision"] for step in result["steps"]]
    assert decisions == ["accepted", "skipped", "accepted"], result
    assert result["skipped_harnesses"] == 1
    assert result["status"] == "completed", result
    assert "skipped" in repo.prompt("prime-agent")


def test_an_operator_commit_mid_run_aborts_with_operator_moved(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"], "commit_operator": str(
            tmp_path / "repo")},
        "omp": {"append": ["DONE"]},
    })
    launch_head = repo.git("rev-parse", "HEAD")
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "aborted", result
    assert result["code"] == "E_SEQ_OPERATOR_MOVED"
    assert result["stop_reason"] == "operator_moved"
    operator_head = repo.git("rev-parse", "HEAD")
    assert operator_head != launch_head
    assert result["operator_head"] == launch_head
    assert repo.branch() in (None, launch_head), (
        "the operator commit is not absorbed into the chain")


# ── T-SEQ-49: security scope ────────────────────────────────────────────
@pytest.mark.parametrize("scenario_key", ["edit_git_config", "edit_git_hook"])
def test_a_git_config_or_hook_change_is_a_violation(tmp_path, scenario_key):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"], scenario_key: str(tmp_path / "repo")},
        "omp": {"append": ["DONE"]},
    })
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "aborted", result
    assert result["code"] == "E_SEQ_GIT_VIOLATION"
    assert result["error"]["kind"] == "git_config_changed"
    assert result["stop_reason"] == "git_violation"
    assert repo.started() == ["hermes"], "the violation is caught at the next boundary"


def test_a_write_to_the_operator_tree_is_detected_as_dirty(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"], "write_operator": str(
            tmp_path / "repo")},
        "omp": {"append": ["DONE"]},
    })
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "aborted", result
    assert result["code"] == "E_SEQ_DIRTY_TREE"
    assert result["stop_reason"] == "operator_moved"
    assert "operator-extra.txt" in (result["error"].get("paths") or [])


def test_the_agent_log_is_redacted_and_capped(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"], "print_secret": True},
        "omp": {"append": ["DONE"]},
    })
    repo.run(sequence=["hermes", "omp"])
    log = (repo.path() / "seq" / "step-1-hermes" / "agent.log").read_text()
    assert "sk-abcdefghijklmnopqrstuvwx" not in log
    assert "[REDACTED]" in log
    assert len(log.encode()) <= 256 * 1024


def test_a_record_edit_after_the_run_is_flagged_never_used_for_control(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"]},
        "omp": {"append": ["DONE"], "record_edit": "TASKS_DIR/seq/step-1-hermes/record.json"},
    })
    # The fake script writes through an absolute operator path; the chain's
    # post-run hash is tamper-evident, not tamper-proof, and says which copy is
    # authoritative.
    path = repo.path() / "seq" / "step-1-hermes" / "record.json"
    script = Path(repo.config["agents"][1]["exec"][1])
    body = script.read_text().replace("TASKS_DIR", str(repo.path()))
    script.write_text(body, encoding="utf-8")
    result = repo.run(sequence=["hermes", "omp"])
    assert result["record_tampered"] is True, result
    assert path.is_file()
    hashes = result["record_hashes"]
    assert any(str(path) == key for key in hashes)


# ── T-SEQ-52: acceptance unknown ────────────────────────────────────────
def test_a_non_regressing_step_with_no_check_ids_is_accepted_unknown(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"]},
        "omp": {"append": ["DONE"]},
    })
    result = repo.run(sequence=["hermes", "omp"])
    step1 = result["steps"][0]
    assert step1["decision"] == "accepted"
    assert step1["acceptance"]["state"] == "unknown"
    assert step1["acceptance"]["result"] == "accepted"


def test_unknown_acceptance_reject_refuses_the_step(tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"]},
        "omp": {"append": ["DONE"]},
    })
    result = repo.run(sequence=["hermes", "omp"],
                      modes={"on_unknown_acceptance": "reject"})
    assert result["steps"][0]["decision"] == "rejected_regression", result
    assert result["steps"][0]["kept_at_head"] is False
    assert repo.branch() == result["base_commit"]


# ── records ─────────────────────────────────────────────────────────────
def test_every_record_carries_schema_version_one_and_is_written_outside_the_tree(
        tmp_path):
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"], "message": "changed by hermes"},
        "omp": {"append": ["DONE"]},
    })
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "completed", result
    task_dir = repo.path()
    for name in ("seq.json", "seq/baseline.json", "seq/handoff.json",
                 "seq/step-1-hermes/record.json",
                 "seq/step-1-hermes/verify.json", "result.json"):
        payload = json.loads((task_dir / name).read_text())
        assert payload["schema_version"] == 1, name
    # The records state the security limitation rather than implying isolation.
    snapshot = json.loads((task_dir / "seq.json").read_text())
    assert "not provided" in snapshot["network_isolation"]
    assert "not a filesystem or network sandbox" in result["network_isolation"]
    # Records live in the gitignored task dir, never inside a step worktree.
    assert not (task_dir / "seq" / "step-1-hermes" / "tree").exists()
    handoff_payload = json.loads((task_dir / "seq" / "handoff.json").read_text())
    assert handoff_payload["steps"] == result["steps"]
    # The agent's message became the commit body, bounded.
    message = (task_dir / "seq" / "step-1-hermes" / "message.txt")
    if message.exists():
        assert len(message.read_text().splitlines()) <= 15


def test_the_shipped_config_agents_are_a_valid_command_pool(tmp_path):
    """The shipped `adverge/config.json` must satisfy the pool predicate.

    Regression for the QA finding on a real install: the config declares
    `command` shell strings and no `exec`, so a pool built from `exec` alone was
    empty and the mode refused `E_SEQ_POOL_TOO_SMALL`. The shipped roster is now
    an active pool whose path is `command`.
    """
    shipped = json.loads(
        (_repo_root() / "adverge" / "config.json")
        .read_text(encoding="utf-8"))
    agents = shipped.get("agents") or []
    assert len(agents) == 7
    assert all(not row.get("exec") for row in agents), "shipped rows use `command`"
    assert all(str(row.get("command") or "").strip() for row in agents)

    chain = chain_mod.Chain("t-shipped", "task", config=shipped,
                            repo_root=tmp_path)
    chain._load_roster()
    chain._compute_pool()
    assert [entry.harness for entry in chain.pool] == \
        [str(row.get("harness") or row.get("id")) for row in agents]
    assert [entry.to_dict()["spawn_mode"] for entry in chain.pool] == \
        ["command"] * len(agents)
    for entry in chain.pool:
        # Health is a separate predicate: the shipped `health_check` commands
        # depend on what the operator has installed. What this checks is that a
        # shipped row has a spawn path at all, not that a CLI binary is present.
        health = chain_mod.health_for(chain._spec(entry.harness))
        assert health["spawn_mode"] == "command"
        assert health["command"] == "available"


def test_a_no_change_chain_still_writes_the_answer(tmp_path):
    repo = make_repo(tmp_path, scenarios={"hermes": {}, "omp": {}})
    result = repo.run(sequence=["hermes", "omp"])

    assert result["status"] in ("no_improvement", "completed")
    final = repo.path() / "final" / "stage_output.md"
    assert final.exists()
    text = final.read_text(encoding="utf-8")
    assert "Sequential result" in text
    assert "changed work.txt for" in text
    assert result["final_output"] == str(final)

# ── a final answer belongs to a finished chain ───────────────────────────
def test_an_aborted_chain_writes_no_final_answer(tmp_path):
    """Aborted is not completed: the earlier step must not become the answer."""
    repo = make_repo(tmp_path, harnesses=("hermes", "omp"), verify="none")
    result = repo.run(sequence=["hermes", "omp"],
                      modes={"chain_timeout_s": 0.000001})
    assert result["status"] == "aborted", result
    assert result["stop_reason"] == "chain_timeout"
    assert result["final_output"] is None
    assert not (repo.path() / "final" / "stage_output.md").exists()

def test_the_final_answer_is_the_committed_artifact_not_the_message(tmp_path):
    """A completed chain publishes what the winning commit changed."""
    repo = make_repo(tmp_path,
                     scenarios={"hermes": {"append": ["FINAL-ARTIFACT"]},
                                "omp": {"append": ["FINAL-ARTIFACT"]}})
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "completed", result
    text = Path(result["final_output"]).read_text(encoding="utf-8")
    assert "## Deliverable" in text
    assert "FINAL-ARTIFACT" in text
    assert "## Step report" in text



# ── the deliverable bounds (§420.1, PART 420) ─────────────────────────────
def _commit_files(tmp_path: Path, files: dict) -> tuple[Path, str]:
    """A repository with one non-root commit containing `files` (name -> text)."""
    root = tmp_path / "bounded-repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    (root / "baseline.txt").write_text("baseline\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "baseline")
    for name, body in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "bounded files")
    return root, git(root, "rev-parse", "HEAD")


def _bounded_chain(root: Path) -> chain_mod.Chain:
    chain = chain_mod.Chain("t420", TASK_TEXT, repo_root=root,
                            task_dir=root / "tasks" / "t420")
    chain.repo_root = root.resolve()
    chain.task_dir = root / "tasks" / "t420"
    chain.task_dir.mkdir(parents=True, exist_ok=True)
    return chain


def test_the_deliverable_names_at_most_fifty_files(tmp_path):
    files = {"f%03d.txt" % index: "body\n" for index in range(55)}
    root, sha = _commit_files(tmp_path, files)
    rows = _bounded_chain(root)._committed_artifacts(sha)
    assert len(rows) == 50
    assert all(row["path"].startswith("f") for row in rows)


def test_the_deliverable_budget_omits_a_file_it_cannot_carry(tmp_path):
    root, sha = _commit_files(tmp_path, {"large.txt": "z" * 70_000,
                                         "small.txt": "ok\n"})
    rows = _bounded_chain(root)._committed_artifacts(sha)
    omitted = [row for row in rows if row.get("note")]
    assert omitted and omitted[0]["path"] == "large.txt"
    assert "budget is exhausted" in omitted[0]["note"]
    assert sum(len(row.get("text") or "") for row in rows) <= 60_000


def test_a_modified_baseline_file_is_rendered_as_diff_hunks(tmp_path):
    root = tmp_path / "modified-repo"
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    (root / "app.py").write_text("old_line = 1\nkeep_me = 2\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "baseline")
    base = git(root, "rev-parse", "HEAD")
    (root / "app.py").write_text("new_line = 1\nkeep_me = 2\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "edit app")
    tip = git(root, "rev-parse", "HEAD")
    chain = _bounded_chain(root)
    chain.base_commit = base
    rows = chain._committed_artifacts(tip)
    assert [row["path"] for row in rows] == ["app.py"]
    text = rows[0]["text"]
    assert "+new_line = 1" in text
    assert " keep_me = 2" in text
    assert "-old_line = 1" in text


def test_a_file_over_the_per_file_cap_is_truncated(tmp_path):
    root, sha = _commit_files(tmp_path, {"huge.txt": "h" * 250_000})
    rows = _bounded_chain(root)._committed_artifacts(sha, limit_chars=1_000_000)
    assert len(rows) == 1
    assert "[... file truncated at 200000 chars ...]" in rows[0]["text"]
    assert len(rows[0]["text"]) < 250_000


def test_a_no_improvement_chain_without_an_accepted_commit_reports_only(tmp_path):
    """No accepted commit: the last spawned step is a report, not an answer."""
    root, _sha = _commit_files(tmp_path, {"unused.txt": "unused\n"})
    chain = _bounded_chain(root)
    message = tmp_path / "message.md"
    message.write_text("A report, not an accepted answer\n", encoding="utf-8")
    chain.steps = [{"n": 1, "agent": "hermes", "harness": "hermes",
                    "decision": "rejected", "spawned": True, "commit": "",
                    "message_path": str(message)}]
    path = chain._write_final_answer("no_improvement", None)
    text = Path(path).read_text(encoding="utf-8")
    assert "## Step report" in text
    assert "## Deliverable" not in text
    assert "No step was accepted" in text


def test_a_step_opens_an_invocation_ledger_and_records_its_context(tmp_path):
    """PART 421: the shared InvocationScope is opened for a chain step and the
    step record carries the composed-plan context facts."""
    repo = make_repo(tmp_path, harnesses=("hermes", "omp"),
                     scenarios={"hermes": {"append": ["DONE"]},
                                "omp": {"append": ["DONE"]}})
    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "completed", result
    second = result["steps"][1]
    context = second.get("context") or {}
    assert context.get("schema_version") == 1
    assert "ladder" in (context.get("prior") or {}).get("triggers", [])
    ledger = (Path(result["task_dir"]) / "seq" / "invocations"
              / ("step-2-" + str(second["harness"])) / "context.jsonl")
    assert ledger.is_file(), "the step's invocation ledger was not written"


def test_a_tracked_ignored_cache_deletion_does_not_abort_the_chain(tmp_path):
    """Baseline staging respects gitignore instead of failing `git add`.

    The worktree contains a tracked cache file under an ignored directory that
    the harness deletes, plus a fresh ignored cache file. `git add` on the
    ignored directory used to exit 1 with E_SEQ_COMMIT_FAILED; the step must
    stage the tracked deletion and real edit, ignore the untracked cache, and
    complete.
    """
    repo = make_repo(tmp_path, scenarios={
        "hermes": {"append": ["DONE"]},
        "omp": {"append": ["DONE"]},
    })
    (repo.root / ".gitignore").write_text("tasks/\n__pycache__/\n",
                                          encoding="utf-8")
    (repo.root / "pkg" / "__pycache__").mkdir(parents=True)
    (repo.root / "pkg" / "__pycache__" / "old.pyc").write_text("old\n")
    git(repo.root, "add", "-f", ".gitignore", "pkg/__pycache__/old.pyc")
    git(repo.root, "commit", "-qm", "tracked cache")
    script = Path(repo.config["agents"][0]["exec"][1])
    body = script.read_text(encoding="utf-8")
    assert "\nexit 0\n" in body
    body = body.replace(
        "\nexit 0\n",
        "\nrm -f pkg/__pycache__/old.pyc\n"
        "mkdir -p pkg/__pycache__\n"
        "printf 'new\\n' > pkg/__pycache__/new.pyc\n"
        "exit 0\n")
    script.write_text(body, encoding="utf-8")
    script.chmod(0o755)

    result = repo.run(sequence=["hermes", "omp"])
    assert result["status"] == "completed", result
    step1 = result["steps"][0]
    committed = repo.git("show", "--name-only", "--format=",
                         step1["commit"]).split()
    assert "work.txt" in committed
    assert "pkg/__pycache__/old.pyc" in committed
    assert "pkg/__pycache__/new.pyc" not in committed
