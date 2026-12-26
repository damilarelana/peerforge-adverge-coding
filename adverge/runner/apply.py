#!/usr/bin/env python3
"""`seq apply` — get a finished chain's winner into the operator's branch (PART 379).

Coding's `apply` verb (`adverge apply <task_id>`) is this module's five
five-precondition fast-forward, run from the `adverge` dispatcher.

The chain never checks out `seq/<task_id>` and never merges into the operator's
branch. The result is preserved on the chain branch and at the retention refs;
applying it is an explicit, reversible action with five preconditions, all
checked before any ref moves (plan §6.8.1):

1. `tasks/<task_id>/seq.json` exists and the run has a non-null winner
   (`completed`, or `no_lift` with a winner). Anything else is
   `E_SEQ_NOTHING_TO_APPLY`.
2. the operator's tree is clean when `apply_requires_clean_tree` is true
   (`E_SEQ_DIRTY_TREE`).
3. the operator's `HEAD` equals the launch base `seq.json.operator_head`; a
   moved HEAD is `E_SEQ_APPLY_HEAD_MOVED` naming the launch base, the current
   HEAD and the manual command.
4. the operator's branch is not `seq/<task_id>`, and `HEAD` is not detached.
5. the branch tip equals `winner.commit`; a moved tip is `E_SEQ_GIT_VIOLATION`.

The action is `git merge --ff-only <branch>`; `tasks/<task_id>/seq/apply.json`
records what happened, and `--delete-branch` removes the chain branch and its
retention refs only after the merge is verified to contain `winner.commit`.
A failed apply moves no ref and leaves the chain branch intact.

This module is stdlib-only at import. It shells out to `git` with an argv list
(never a shell string), so a task id or ref name cannot become a command.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, Optional

GIT_TIMEOUT_S = 120
APPLY_RECORD = "apply.json"
SEQ_RECORD = "seq.json"

#: The statuses whose winner may be applied (§6.8: head differs from base and a
#: step owns it). `completed` first; `no_lift` only with a winner.
APPLICABLE_STATUSES = ("completed", "no_lift")

E_SEQ_NOTHING_TO_APPLY = "E_SEQ_NOTHING_TO_APPLY"
E_SEQ_DIRTY_TREE = "E_SEQ_DIRTY_TREE"
E_SEQ_APPLY_HEAD_MOVED = "E_SEQ_APPLY_HEAD_MOVED"
E_SEQ_GIT_VIOLATION = "E_SEQ_GIT_VIOLATION"
E_SEQ_BAD_CONFIG = "E_SEQ_BAD_CONFIG"


class ApplyError(RuntimeError):
    """A runtime failure after a refusal was impossible (git missing, I/O)."""


class ApplyRefusal(ApplyError):
    """A named refusal; nothing has moved when this is raised."""

    def __init__(self, code: str, message: str, **detail: Any):
        super().__init__(message)
        self.code = code
        self.detail = message
        self.extra = detail

    def to_payload(self) -> Dict[str, Any]:
        payload = {"applied": False, "error": {"code": self.code,
                                               "message": self.detail}}
        if self.extra:
            payload["error"]["detail"] = dict(self.extra)
        return payload


class GitFailure(ApplyError):
    """git could not answer at all: missing binary, unreadable repository, timeout."""


# ── small file/git helpers ───────────────────────────────────────────────────


def _read_json(path: Path) -> Optional[dict]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_json(path: Path, payload: dict) -> None:
    """Atomic write; a reader never sees a half-written record."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp.%d" % os.getpid())
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, path)


def _git(repo_root: Path, *args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            ["git", *args], cwd=str(repo_root), capture_output=True,
            text=True, timeout=GIT_TIMEOUT_S, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise GitFailure("git %s failed to run: %s" % (" ".join(args), exc))


def _git_out(repo_root: Path, *args: str) -> str:
    proc = _git(repo_root, *args)
    if proc.returncode != 0:
        raise GitFailure("git %s failed: %s" % (
            " ".join(args), (proc.stderr or proc.stdout or "").strip()))
    return proc.stdout.strip()


def _git_toplevel(start: Path) -> Optional[Path]:
    proc = _git(Path(start), "rev-parse", "--show-toplevel")
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    return Path(proc.stdout.strip())


def _resolve_commit(repo_root: Path, ref: str) -> Optional[str]:
    proc = _git(repo_root, "rev-parse", "--verify", "--quiet", "%s^{commit}" % ref)
    if proc.returncode != 0:
        return None
    value = proc.stdout.strip()
    return value or None


def _config_policy(key: str, default: Any) -> Any:
    """The configured `modes.swarm_sequential.<key>`, or a default.

    Only used when the launch snapshot did not record a `settings` block: what
    the run was launched with is authoritative for its own apply.
    """
    try:
        from adverge.config_loader import load_global_config
        from adverge.modes.pool import mode_config

        return mode_config(load_global_config() or {}, "swarm_sequential").get(
            key, default)
    except Exception:  # noqa: BLE001 - an unreadable config is not a policy change
        return default


def _policy(snapshot: Dict[str, Any], key: str, default: Any) -> Any:
    settings = snapshot.get("settings")
    if isinstance(settings, dict) and key in settings:
        return settings[key]
    return _config_policy(key, default)


def _snapshot_facts(task_dir: Path, task_id: str) -> Dict[str, Any]:
    """Read the chain's own records; refuse when there is nothing to apply."""
    snapshot = _read_json(task_dir / SEQ_RECORD)
    if snapshot is None:
        raise ApplyRefusal(
            E_SEQ_NOTHING_TO_APPLY,
            "no chain snapshot at %s" % (task_dir / SEQ_RECORD))
    handoff = _read_json(task_dir / "seq" / "handoff.json") or {}
    run_result = _read_json(task_dir / "result.json") or {}
    status = (snapshot.get("status") or handoff.get("status")
              or run_result.get("status"))
    # A sequential chain has no winner: the step whose content stands is
    # `promoted`. Old records predate the rename, so `winner` stays a fallback.
    winner = (snapshot.get("promoted") or snapshot.get("winner")
              or handoff.get("promoted") or handoff.get("winner")
              or run_result.get("promoted") or run_result.get("winner"))
    if not isinstance(winner, dict) or not winner:
        raise ApplyRefusal(
            E_SEQ_NOTHING_TO_APPLY,
            "the chain run has no winner (status %r)" % (status,))
    if status not in APPLICABLE_STATUSES:
        raise ApplyRefusal(
            E_SEQ_NOTHING_TO_APPLY,
            "status %r has nothing to apply; only %s with a winner can be applied"
            % (status, " / ".join(APPLICABLE_STATUSES)))
    commit = winner.get("commit")
    if not isinstance(commit, str) or not commit.strip():
        raise ApplyRefusal(
            E_SEQ_NOTHING_TO_APPLY,
            "the recorded winner has no commit: %r" % (winner,))
    return {"snapshot": snapshot, "handoff": handoff,
            "result": run_result, "status": status, "winner": winner,
            "branch": str(snapshot.get("branch") or ("seq/%s" % task_id))}


def _refuse_dirty(repo_root: Path) -> None:
    proc = _git(repo_root, "status", "--porcelain")
    if proc.returncode != 0:
        raise ApplyRefusal(
            E_SEQ_GIT_VIOLATION,
            "cannot read the operator's tree status: %s"
            % (proc.stderr or proc.stdout or "").strip())
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    if lines:
        shown = ", ".join(line.strip() for line in lines[:5])
        raise ApplyRefusal(
            E_SEQ_DIRTY_TREE,
            "the operator's tree is not clean (%d change(s): %s); commit or "
            "stash them, then re-run `adverge apply`"
            % (len(lines), shown))


def apply(task_id: str, *, repo_root: Optional[Path | str] = None,
          tasks_dir: Optional[Path | str] = None,
          keep_branch: Optional[bool] = None) -> Dict[str, Any]:
    """Fast-forward the operator's branch to the chain's winner.

    `keep_branch`: `None` uses the run's `keep_branch_after_apply` policy,
    `True` keeps `seq/<task_id>` and its retention refs, `False` deletes them
    after the merge is verified. Raises `ApplyRefusal` for a named precondition
    failure (nothing moved) and `ApplyError` for a runtime failure.
    """
    name = str(task_id or "").strip()
    if not name or name in (".", "..") or "/" in name or "\\" in name:
        raise ApplyRefusal(E_SEQ_BAD_CONFIG,
                           "invalid task id %r" % (task_id,))
    if tasks_dir is None:
        # Resolve the same `tasks/` root the chain wrote into.
        if repo_root is not None:
            tasks_dir = Path(repo_root) / "tasks"
        else:
            toplevel = _git_toplevel(Path.cwd())
            tasks_dir = ((toplevel or Path.cwd()) / "tasks")
    task_dir = Path(tasks_dir) / name
    if not task_dir.is_dir():
        raise ApplyRefusal(E_SEQ_NOTHING_TO_APPLY,
                           "no task directory at %s" % task_dir)

    facts = _snapshot_facts(task_dir, name)
    snapshot = facts["snapshot"]
    winner = facts["winner"]
    branch_ref = facts["branch"]
    expected_branch = "seq/%s" % name

    if repo_root is None:
        repo_root = _git_toplevel(Path.cwd()) or _git_toplevel(task_dir)
        if repo_root is None:
            raise ApplyRefusal(
                E_SEQ_GIT_VIOLATION,
                "the operator's tree is not a git repository; applying a chain "
                "branch needs the repository that holds %s" % expected_branch)
    repo_root = Path(repo_root)
    if _git_toplevel(repo_root) is None:
        raise ApplyRefusal(E_SEQ_GIT_VIOLATION,
                           "%s is not a git worktree" % repo_root)

    # 1. winner/status checked above (`_snapshot_facts`) before any ref is read.
    # 2. clean tree
    if bool(_policy(snapshot, "apply_requires_clean_tree", True)):
        _refuse_dirty(repo_root)

    # 3. operator HEAD is still the launch base
    operator_head = snapshot.get("operator_head")
    current_head = _resolve_commit(repo_root, "HEAD")
    if current_head is None:
        raise ApplyRefusal(E_SEQ_GIT_VIOLATION,
                           "cannot resolve the operator's HEAD")
    if not isinstance(operator_head, str) or not operator_head.strip():
        raise ApplyRefusal(
            E_SEQ_BAD_CONFIG,
            "seq.json records no operator_head; the launch base is unknown, so a "
            "fast-forward cannot be proven safe")
    launch_head = _resolve_commit(repo_root, operator_head) or operator_head
    if launch_head != current_head:
        raise ApplyRefusal(
            E_SEQ_APPLY_HEAD_MOVED,
            "the operator's HEAD moved since the chain started (launch base %s, "
            "current HEAD %s); the fast-forward is no longer provable. Merge "
            "manually with `git merge %s`, or re-run the chain"
            % (launch_head, current_head, expected_branch),
            operator_head=launch_head, current_head=current_head,
            manual_command="git merge %s" % expected_branch)

    # 4. the operator is on a branch, and it is not the chain's own branch
    proc = _git(repo_root, "symbolic-ref", "--quiet", "--short", "HEAD")
    if proc.returncode != 0 or not proc.stdout.strip():
        raise ApplyRefusal(
            E_SEQ_APPLY_HEAD_MOVED,
            "the operator's HEAD is detached; check out the branch the run started "
            "on (`git switch <branch>`) and re-run `adverge apply %s`"
            % name)
    operator_branch = proc.stdout.strip()
    if operator_branch == expected_branch:
        raise ApplyRefusal(
            E_SEQ_GIT_VIOLATION,
            "the operator's tree is on the chain branch %s; check out the branch "
            "the run started on before applying" % expected_branch)

    # 5. the chain branch tip is still the recorded winner
    if _resolve_commit(repo_root, branch_ref) is None:
        raise ApplyRefusal(
            E_SEQ_NOTHING_TO_APPLY,
            "the chain branch %s no longer exists; nothing left to apply"
            % branch_ref)
    tip = _resolve_commit(repo_root, branch_ref)
    winner_commit = _resolve_commit(repo_root, str(winner["commit"]))
    if winner_commit is None:
        raise ApplyRefusal(
            E_SEQ_GIT_VIOLATION,
            "the recorded winner commit %s is not in this repository"
            % winner["commit"])
    if tip != winner_commit:
        raise ApplyRefusal(
            E_SEQ_GIT_VIOLATION,
            "the chain branch %s moved after the run (recorded winner %s, branch "
            "tip %s); refusing to apply a commit the run did not record"
            % (branch_ref, winner_commit, tip))

    # ── the action: a fast-forward only ──
    merge = _git(repo_root, "merge", "--ff-only", branch_ref)
    if merge.returncode != 0:
        raise ApplyRefusal(
            E_SEQ_GIT_VIOLATION,
            "git merge --ff-only %s refused: %s"
            % (branch_ref, (merge.stderr or merge.stdout or "").strip()))
    applied = _resolve_commit(repo_root, "HEAD")
    if applied != winner_commit:
        raise ApplyError(
            "git merge --ff-only %s did not land on the recorded winner (%s != %s)"
            % (branch_ref, applied, winner_commit))

    # The merge is verified to contain the winner before any branch is deleted.
    kept = bool(_policy(snapshot, "keep_branch_after_apply", True))
    if keep_branch is True:
        kept = True
    elif keep_branch is False:
        kept = False
    delete_error = ""
    if not kept:
        try:
            _git_out(repo_root, "branch", "-D", branch_ref)
            refs = _git_out(repo_root, "for-each-ref", "--format=%(refname)",
                            "refs/seq/%s/" % name)
            for ref in refs.splitlines():
                ref = ref.strip()
                if ref:
                    _git_out(repo_root, "update-ref", "-d", ref)
        except GitFailure as exc:
            kept = True
            delete_error = str(exc)

    record = {
        "schema_version": 1,
        "task_id": name,
        "applied_at": time.time(),
        "apply_method": "fast-forward",
        "apply_previous_head": current_head,
        "apply_commit": applied,
        "operator_branch": operator_branch,
        "kept_branch": kept,
    }
    if delete_error:
        record["delete_error"] = delete_error
    apply_path = task_dir / "seq" / APPLY_RECORD
    try:
        _write_json(apply_path, record)
    except OSError as exc:
        raise ApplyError("applied %s but could not write %s: %s"
                         % (applied, apply_path, exc))
    # §6.12: the run record carries `applied_commit`, null until apply.
    run_path = task_dir / "result.json"
    run_result = dict(facts["result"] or {})
    if run_result:
        run_result["applied_commit"] = applied
        try:
            _write_json(run_path, run_result)
        except OSError:
            pass

    if delete_error:
        raise ApplyError("applied %s but deleting %s failed: %s"
                         % (applied, branch_ref, delete_error))
    return dict(record, applied=True, status="applied",
                apply_json=str(apply_path), branch=branch_ref)
