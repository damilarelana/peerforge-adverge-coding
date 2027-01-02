#!/usr/bin/env python3
"""The CLI-harness lifecycle (Part 9.0), executed by `peerforge-spawn`.

An agent declared with an `exec` list is run as a supervised subprocess in its own
0700 workspace: one process group, a hard deadline that kills the group, captured
stdout/stderr and, on failure, the crate's one retry. The HTTP path in
`spawn_agent` is untouched, so no existing configuration changes behaviour.

Both paths return the same four fields, which is what makes the swap invisible:
`{exit_code, stdout, stderr, duration_ms, timeout}`.

Part 379 adds :func:`run_in_worktree`: the same supervised process group, but
with `cwd` set to a caller-owned git worktree and a persistent task-owned
workspace instead of a deleted tempdir, plus a post-run `diff_stat`. It is the
spawn path `swarm_sequential` uses; the legacy :func:`run_harness` keeps its
tempdir behaviour for existing callers.

Part 379 (QA follow-up) adds a second, honest CLI-harness path to
:func:`run_in_worktree`: an agent that declares no `exec` but does declare a
non-empty `command` string (the documented, shipped schema) is run as
``/bin/sh -lc <command>`` with the prompt written to its **stdin**. `exec` stays
preferred — an agent that declares both is run through `exec` — and the step
record, the pool snapshot, and the health record name which path ran
(``spawn_mode: "exec" | "command"``). The command path cannot make an interactive
CLI read stdin, so a harness that ignores stdin is bounded only by the step
timeout (the process group is killed at the deadline); that limitation is stated
in the run record rather than assumed away.
"""
from __future__ import annotations

import os
import signal
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

#: How much of a child's output is kept (PART 407). `communicate()` reads to EOF
#: into memory, so one harness printing without end — by accident or on purpose —
#: took the runner down with it, and a run that dies mid-stage has destroyed the
#: work it was verifying. The kept prefix is where a draft's claim is; the rest
#: is counted as truncated rather than silently kept or silently dropped.
STDOUT_CAP_BYTES = 16 * 1024 * 1024
STDERR_CAP_BYTES = 4 * 1024 * 1024


def _drain_capped(stream: Any, cap: int, sink: List[Tuple[bytes, bool]],
                  activity: Optional[List[float]] = None) -> None:
    """Read one pipe to EOF, keeping at most ``cap`` bytes, into ``sink``.

    The surplus is read and discarded: a child blocked on a full pipe is a hang,
    and closing the pipe early kills a process that is doing nothing wrong but
    talking too much. One reader per stream keeps stdout and stderr independent.
    ``activity`` is a one-cell wall clock the supervisor uses for the stall
    watchdog; any byte on either stream counts as life.
    """
    kept = bytearray()
    truncated = False
    try:
        while True:
            # read1 returns the bytes available now; read(n) may wait for the
            # whole buffer, which would hide liveness until EOF.
            reader = getattr(stream, "read1", stream.read)
            chunk = reader(65536)
            if not chunk:
                break
            if activity is not None:
                activity[0] = time.monotonic()
            if isinstance(chunk, str):
                chunk = chunk.encode("utf-8", "replace")
            room = cap - len(kept)
            if room > 0:
                kept.extend(chunk[:room])
            if len(chunk) > max(0, room):
                truncated = True
    except (OSError, ValueError):
        pass
    finally:
        try:
            stream.close()
        except OSError:
            pass
    sink.append((bytes(kept), truncated))


def _supervise(process: "subprocess.Popen", timeout_ms: int,
               stdin_text: Optional[str] = None,
               stall_ms: int = 0) -> Tuple[bytes, bytes, bool, bool, bool, bool]:
    """Drain both pipes with bounded readers, then wait or kill the group.

    Returns ``(stdout, stderr, timed_out, stalled, stdout_truncated,
    stderr_truncated)``. ``stall_ms`` > 0 kills the group when neither stream has
    produced a byte for that long; it is a liveness bound beside the wall clock,
    never a shorter hard deadline. The join after exit is bounded at five seconds
    so a grandchild that inherited the pipe cannot hang the guard.
    """
    sinks: Dict[str, List[Tuple[bytes, bool]]] = {"out": [], "err": []}
    activity = [time.monotonic()]
    readers = [
        threading.Thread(target=_drain_capped,
                         args=(process.stdout, STDOUT_CAP_BYTES, sinks["out"], activity),
                         daemon=True),
        threading.Thread(target=_drain_capped,
                         args=(process.stderr, STDERR_CAP_BYTES, sinks["err"], activity),
                         daemon=True),
    ]
    for reader in readers:
        reader.start()
    if stdin_text is not None and process.stdin is not None:
        try:
            process.stdin.write(stdin_text.encode("utf-8"))
            process.stdin.flush()
            process.stdin.close()
        except (BrokenPipeError, ValueError, OSError):
            pass
    timed_out = False
    stalled = False
    stop_watch = threading.Event()
    kill_lock = threading.Lock()

    def _kill_group() -> None:
        nonlocal timed_out, stalled
        with kill_lock:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except OSError:
                process.kill()

    def _watch() -> None:
        nonlocal stalled
        while not stop_watch.wait(1.0):
            if stall_ms <= 0:
                return
            if (time.monotonic() - activity[0]) * 1000.0 >= stall_ms:
                stalled = True
                _kill_group()
                return

    watcher = threading.Thread(target=_watch, daemon=True)
    watcher.start()
    try:
        process.wait(timeout=timeout_ms / 1000.0)
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_group()
        try:
            process.wait(timeout=5.0)
        except subprocess.TimeoutExpired:  # pragma: no cover - unkillable child
            pass
    finally:
        stop_watch.set()
        watcher.join(timeout=2.0)
    for reader in readers:
        reader.join(timeout=5.0)
    out_bytes, out_trunc = sinks["out"][0] if sinks["out"] else (b"", False)
    err_bytes, err_trunc = sinks["err"][0] if sinks["err"] else (b"", False)
    return (out_bytes, err_bytes, timed_out, stalled, bool(out_trunc),
            bool(err_trunc))

def agent_spawn_mode(agent: Mapping[str, Any]) -> Optional[str]:
    """Which CLI-harness path a roster row declares, or ``None``.

    ``exec`` is preferred: an argv is non-interactive by construction and
    carries the prompt as its last argument. A row with no `exec` but a
    non-empty `command` string is the shipped/documented shape; it runs under
    ``/bin/sh -lc`` with the prompt on stdin. A row with neither has no CLI
    spawn path at all.
    """
    argv = [str(part) for part in (agent.get("exec") or []) if str(part)]
    if argv:
        return "exec"
    if str(agent.get("command") or "").strip():
        return "command"
    return None


def _python_run(argv: Sequence[str], cwd: Optional[str], env: Optional[Dict[str, str]],
                timeout_ms: int,
                argv_prefix: Sequence[str] = (),
                stall_ms: int = 0) -> Dict[str, Any]:
    started = time.monotonic()
    process = subprocess.Popen(
        list(argv_prefix or ()) + list(argv), cwd=cwd, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        start_new_session=True,
    )
    # PART 407: bounded capture. The exit code, the timeout flag and the shape of
    # the record are unchanged; only the volume the parent will hold is bounded.
    out, err, timed_out, stalled, out_trunc, err_trunc = _supervise(
        process, timeout_ms, stall_ms=stall_ms)
    duration = int((time.monotonic() - started) * 1000)
    result = {
        "exit_code": 124 if (timed_out or stalled) else (process.returncode if process.returncode is not None else -1),
        "stdout": (out or b"").decode("utf-8", "replace"),
        "stderr": ((err or b"").decode("utf-8", "replace")
                   if not (timed_out or stalled) else
                   ("stalled %dms" % stall_ms if stalled else "timeout %dms" % timeout_ms)),
        "duration_ms": duration,
        "timeout": timed_out,
        "stdout_truncated": out_trunc,
        "stderr_truncated": err_trunc,
    }
    if stalled:
        # Additive key: a pre-existing harness keeps the exact result shape it
        # had; only a stall advertises itself.
        result["stalled"] = True
    return result


def _python_run_stdin(argv: Sequence[str], cwd: Optional[str],
                      env: Optional[Dict[str, str]], timeout_ms: int,
                      stdin_text: str,
                      argv_prefix: Sequence[str] = (),
                      stall_ms: int = 0) -> Dict[str, Any]:
    """The supervised process group of :func:`_python_run`, with text on stdin.

    Kept separate so the `exec` path's Popen/communicate sequence is untouched
    (PART 379: the exec behaviour stays byte-for-byte). The prompt is written to
    the child's stdin and stdin is closed at EOF by ``communicate(input=...)``;
    a harness that never reads stdin simply blocks until the deadline kills the
    process group.
    """
    started = time.monotonic()
    process = subprocess.Popen(
        list(argv_prefix or ()) + list(argv), cwd=cwd, env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        start_new_session=True,
    )
    # PART 407: bounded capture, and the prompt is written by the supervisor so
    # stdin is closed exactly once (a child that reads to EOF must see it).
    out, err, timed_out, stalled, out_trunc, err_trunc = _supervise(
        process, timeout_ms, stdin_text=stdin_text, stall_ms=stall_ms)
    duration = int((time.monotonic() - started) * 1000)
    result = {
        "exit_code": 124 if (timed_out or stalled) else (process.returncode if process.returncode is not None else -1),
        "stdout": (out or b"").decode("utf-8", "replace"),
        "stderr": ((err or b"").decode("utf-8", "replace")
                   if not (timed_out or stalled) else
                   ("stalled %dms" % stall_ms if stalled else "timeout %dms" % timeout_ms)),
        "duration_ms": duration,
        "timeout": timed_out,
        "stdout_truncated": out_trunc,
        "stderr_truncated": err_trunc,
    }
    if stalled:
        # Additive key: a pre-existing harness keeps the exact result shape it
        # had; only a stall advertises itself.
        result["stalled"] = True
    return result


def _agent_env(agent: Mapping[str, Any]) -> Dict[str, str]:
    """The harness environment: the operator's, overlaid with the agent's `env`."""
    env = dict(os.environ)
    for key, value in (agent.get("env") or {}).items():
        env[str(key)] = str(value)
    return env


def sandbox_plan(agent: Mapping[str, Any], writable: Path | str) -> Dict[str, Any]:
    """PART 409: the filesystem sandbox this spawn may run under.

    `agent.sandbox_mode` (or `PEERFORGE_SANDBOX_MODE`) is `none` (default),
    `auto` or `bwrap`. `bwrap` refuses a host that cannot sandbox; `auto`
    records `unavailable` and runs bare. The writable root is the workspace or
    worktree the harness was given — never the repository.
    """
    from adverge.subsystems import sandbox

    mode = str(agent.get("sandbox_mode")
               or os.environ.get("PEERFORGE_SANDBOX_MODE") or "none")
    plan = sandbox.build(mode, writable, [writable])
    if plan["mode"] == "invalid":
        raise ValueError(plan["reason"])
    if mode == "bwrap" and plan["mode"] != "bwrap":
        raise ValueError(plan["reason"])
    return plan


def lease_wrap(argv: Sequence[str], agent: Mapping[str, Any], timeout: int
                ) -> tuple[list[str], str]:
    """Wrap a CLI harness argv in the shared GPU lease when it declares one.

    PART 392. The declaration is opt-in (`gpu_lease: local|heavy`): a harness
    that calls a cloud API must not queue behind a local GPU lock. A checkout
    without `scripts/gpu_lease.py` is an error only when a lease is declared,
    because silently running outside the lock is the defect this Part closes.
    """
    command = [str(part) for part in argv]
    raw = (agent.get("gpu_lease") if hasattr(agent, "get")
           else getattr(agent, "gpu_lease", ""))
    declared = str(raw or "").strip().lower()
    base = ""
    for key in ("api_base", "base_url", "host", "url"):
        value = agent.get(key) if hasattr(agent, "get") else getattr(agent, key, "")
        if value:
            base = str(value)
            break
    if not declared and not base:
        return command, ""
    try:
        from scripts import gpu_lease
    except Exception:  # noqa: BLE001 - a package layout may not import as a package
        try:
            import gpu_lease  # type: ignore
        except Exception as exc:
            # A lease declaration or a named endpoint that the process cannot
            # classify is named, not ignored: silently running outside the lock
            # is the defect this Part closes.
            raise ValueError(
                "gpu_lease is declared or an endpoint is named but "
                "scripts/gpu_lease.py is not importable: %s" % exc) from exc
    return gpu_lease.wrap_for_agent(
        agent, command, timeout=max(1.0, float(timeout)))


def run_harness(agent: Mapping[str, Any], prompt: str, *,
                timeout: int = 120) -> Dict[str, Any]:
    """Run the agent's `exec` argv with the prompt appended, supervised.

    This is the legacy scratch-workspace path (Part 9.0): the workspace is a
    temporary directory and is removed afterwards, so a caller that needs the
    agent's edits to survive must use :func:`run_in_worktree` instead.
    """
    argv = [str(part) for part in (agent.get("exec") or [])]
    if not argv:
        raise ValueError("agent declares no exec argv")
    argv.append(prompt)
    argv, lease_mode = lease_wrap(argv, agent, timeout)
    env = _agent_env(agent)
    workspace = Path(tempfile.mkdtemp(prefix="pf-harness-"))
    os.chmod(workspace, 0o700)
    timeout_ms = int(timeout) * 1000
    stall_ms = max(0, int(float(os.environ.get("PEERFORGE_STALL_TIMEOUT_S", "600")) * 1000))
    try:
        plan = sandbox_plan(agent, workspace)
        # PART 409: the native tier cannot be wrapped without changing what it
        # is, so a sandboxed spawn takes the supervised Python path it already
        # falls back to. `none` keeps the native launch exactly as it was.
        native = (_native(argv, workspace, env, timeout_ms)
                  if plan["mode"] != "bwrap" else None)
        result = native if native is not None else _python_run(
            argv, str(workspace), env, timeout_ms, argv_prefix=plan["argv"],
            stall_ms=stall_ms)
        result = dict(result)
        result["sandbox"] = plan["mode"]
        if lease_mode:
            # PART 392 adds this key only to a declared-lease spawn; every
            # pre-existing harness keeps the exact result shape it had.
            result["gpu_lease"] = lease_mode
        return result
    finally:
        # The workspace is the agent's, not ours to keep: 0700 and removed after.
        for child in sorted(workspace.rglob("*"), reverse=True):
            try:
                child.unlink() if child.is_file() else child.rmdir()
            except OSError:
                pass
        try:
            workspace.rmdir()
        except OSError:
            pass


def _git_diff_stat(cwd: Path) -> str:
    """`git -C <cwd> diff --stat` after the run, or a statement that there was none.

    The stat is evidence for the step record; an untracked file is deliberately
    not invented into it — the chain's later commit is the authority on what
    changed.
    """
    try:
        proc = subprocess.run(
            ["git", "-C", str(cwd), "diff", "--stat", "--no-color"],
            capture_output=True, text=True, timeout=30,
            env={**os.environ, "GIT_CONFIG_GLOBAL": os.devnull,
                 "GIT_CONFIG_SYSTEM": os.devnull})
    except (OSError, subprocess.SubprocessError):
        return "diff unavailable"
    if proc.returncode != 0:
        return "diff unavailable"
    text = (proc.stdout or "").strip()
    return text or "no files changed"


def run_in_worktree(agent: Mapping[str, Any], prompt: str, *,
                    cwd: Path | str, workspace_dir: Path | str,
                    timeout: int = 120,
                    capture_diff: bool = True) -> Dict[str, Any]:
    """Run one CLI-harness turn with ``cwd`` = a real worktree.

    The Part 379 spawn spike (T-SEQ-48). Differences from :func:`run_harness`,
    which this does not change:

    *   the working directory is the caller's worktree (the chain's per-step
        checkout), so the agent's edits are visible to the chain;
    *   the ``workspace_dir`` is a *persistent* 0700 directory (task-owned), never
        a tempdir and never removed by this function — it is where the harness
        puts logs or scratch state and where evidence may be inspected after;
    *   the result carries ``diff_stat`` from ``git -C cwd diff --stat`` after
        the run, so the caller can record what the step touched before the
        runner's own commit.

    Two spawn paths, in preference order (PART 379 QA follow-up):

    *   ``exec`` — the argv is run as-is with the prompt appended as its last
        argument (the pre-existing behaviour, unchanged);
    *   ``command`` — no `exec`, but a non-empty `command` string: the row runs
        as ``/bin/sh -lc <command>`` and the prompt is written to its **stdin**,
        which is the shape the shipped ``adverge/config.json`` and
        :mod:`adverge.config.schema.json` declare. ``exec`` is preferred when
        both are present. A harness that ignores stdin is bounded by ``timeout``
        (the process group is killed at the deadline) — this function cannot make
        an interactive CLI consume its prompt, and does not claim to.

    The workspace and the worktree are two directories on purpose: conflating
    them would let a cleanup of scratch state delete the step's edits.
    """
    spawn_mode = agent_spawn_mode(agent)
    if spawn_mode is None:
        raise ValueError("agent declares no exec argv or command")
    if spawn_mode == "exec":
        # The pre-existing expression, unchanged, so the exec path is
        # byte-for-byte what it was before the command path existed.
        argv = [str(part) for part in (agent.get("exec") or [])]
        argv.append(prompt)
        stdin_text = None
    else:
        argv = ["/bin/sh", "-lc", str(agent.get("command"))]
        stdin_text = prompt
    argv, lease_mode = lease_wrap(argv, agent, timeout)
    workdir = Path(cwd)
    if not workdir.is_dir():
        raise ValueError("cwd is not a directory: %s" % workdir)
    workspace = Path(workspace_dir)
    workspace.mkdir(parents=True, exist_ok=True)
    os.chmod(workspace, 0o700)
    env = _agent_env(agent)
    env.setdefault("PEERFORGE_WORKTREE", str(workdir))
    env.setdefault("PEERFORGE_HARNESS_WORKSPACE", str(workspace))
    timeout_ms = max(1, int(timeout)) * 1000
    stall_ms = max(0, int(float(os.environ.get("PEERFORGE_STALL_TIMEOUT_S", "600")) * 1000))
    # The native tier is deliberately not used here. Its loader records a
    # discovery log into the *parent* process's cwd while resolving a crate — in
    # a chain that cwd is the operator's repository, so an untracked `ledger/`
    # would make the next step's clean-tree check fire `E_SEQ_DIRTY_TREE`. The
    # chain's spawn contract is the supervised Python process group below:
    # 0700 workspace, own session, deadline that kills the group. `run_harness`
    # keeps the native tier it had.
    if stdin_text is None:
        plan = sandbox_plan(agent, workdir)
        result = _python_run(argv, str(workdir), env, timeout_ms,
                             argv_prefix=plan["argv"], stall_ms=stall_ms)
    else:
        plan = sandbox_plan(agent, workdir)
        result = _python_run_stdin(argv, str(workdir), env, timeout_ms,
                                   stdin_text, argv_prefix=plan["argv"],
                                   stall_ms=stall_ms)
    result = dict(result)
    result["sandbox"] = plan["mode"]
    if lease_mode:
        # PART 392 adds this key only to a declared-lease spawn; every
        # pre-existing harness keeps the exact result shape it had.
        result["gpu_lease"] = lease_mode
    if capture_diff:
        result["diff_stat"] = _git_diff_stat(workdir)
    return result


def _native(argv: Sequence[str], workspace: Path, env: Dict[str, str],
            timeout_ms: int) -> Optional[Dict[str, Any]]:
    """The crate's executor, live since its deadline was fixed.

    `pf_spawn_run` now polls non-blocking pipes against the deadline and signals the
    child unconditionally, so a hung harness dies on time: `sleep 5` under a 1000 ms
    limit returns in 1.03 s with `124 / timeout: true` (it was 5.03 s). The Python
    process-group path remains and is used when the artefact is absent or refused —
    `PEERFORGE_NATIVE=0` still turns the whole tier off.
    """
    try:
        from adverge.native import spawn as _native_spawn
    except Exception:
        return None
    out = _native_spawn.run(argv, cwd=str(workspace), env=env, timeout_ms=timeout_ms)
    if not out:
        return None
    return {
        "exit_code": int(out.get("exit_code", -1)),
        "stdout": out.get("stdout") or "",
        "stderr": out.get("stderr") or "",
        "duration_ms": int(out.get("duration_ms") or 0),
        "timeout": bool(out.get("timeout")),
    }
