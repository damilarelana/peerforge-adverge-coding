"""Agent spawning — the only place a harness is executed (Parts 3.1, 56).

Two execution modes:

``offline`` (default)
    The deterministic drafting code in ``adverge.phases.generate`` produces the
    draft; this module records it, charges the cost tracker, and returns the
    same result shape as a live call. It exists so the pipeline is testable and
    demoable without network access. It is *not* presented as an LLM.

``http``
    A real OpenAI-compatible call to the agent's ``api_base`` using its
    ``api_key_env``. A missing key is a hard error (never a silent offline
    fallback): the caller asked for a live agent.

Every spawn runs in an isolated workspace with mode 0700 and a hard timeout.
"""
from __future__ import annotations

import http.client
import itertools
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Mapping, Optional, Sequence

from adverge.isolation import enforce_workspace_permissions
from adverge.routing.failover import (KIND_HTTP, KIND_NETWORK, KIND_PROTOCOL,
                                      KIND_TIMEOUT,
                                      Attempt, Failure, candidate_agents,
                                      delay_for, policy_for, summarise)
from adverge.routing.health import HealthBoard
from adverge.routing.budget import default_budget, estimate_tokens
from adverge.runner.invocation import (InvocationScope,
                                       estimate_tokens as estimate_prompt_tokens)

#: The orchestrator writes the retrieval-gated memory to this file at run start
#: (Part 37.1 / §53.3). The spawner carries it into the prompt; it does not re-run
#: retrieval per call, and an absent file changes nothing.
MEMORY_CONTEXT = "memory_context.txt"
MEMORY_MARKER = "## Prior work context (repository memory)"
MEMORY_MAX_CHARS = 4000


def _memory_block(task_dir: Optional[Path]) -> str:
    """The loaded memory beside a task, if one was written."""
    if task_dir is None:
        return ""
    base = Path(task_dir)
    for candidate in (base, base.parent, base.parent.parent):
        path = candidate / MEMORY_CONTEXT
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace").strip()
        except OSError:
            continue
        if not text:
            continue
        from adverge.integrity import harness_trust

        return "%s\n\n%s" % (
            MEMORY_MARKER,
            harness_trust.fence(text[:MEMORY_MAX_CHARS], "repository memory"))
    return ""


def _with_memory(prompt: str, task_dir: Optional[Path]) -> str:
    block = _memory_block(task_dir)
    if not block or MEMORY_MARKER in prompt:
        return prompt
    return prompt.rstrip() + "\n\n" + block + "\n"


def _action_monitor(config: Optional[Mapping[str, Any]],
                    task_dir: Optional[Path]):
    """Build the pre-spawn monitor for one spawn (default mode: observe).

    Invalid monitor configuration is a named refusal rather than a silent
    fallback; the caller receives the exception so no agent is spawned.
    """
    from adverge.integrity import action_monitor

    try:
        return action_monitor.PreSpawnMonitor.from_config(
            config, task_dir=task_dir)
    except ValueError as exc:
        raise AgentError("action_monitor_invalid: %s" % exc) from exc


def _monitor_spawn(agent_id: str, phase: str, prompt: str,
                   argv: Sequence[Any], config: Optional[Mapping[str, Any]],
                   task_dir: Optional[Path]):
    """Review one outgoing spawn; returns a refusal error or the empty string.

    A team-scoped block (lead or monitor-tamper) writes `.blocked.json` so the
    run parks for human review; a member block refuses just this spawn.
    """
    monitor = _action_monitor(config, task_dir)
    review = monitor.review(
        agent=agent_id, text=prompt, role=monitor.role_for(agent_id),
        kind="spawn", phase=str(phase), argv=tuple(argv or ()))
    if not review.get("blocked"):
        return ""
    if review.get("containment") == "team" and task_dir is not None:
        try:
            from adverge.membership.hook import write_blocked

            write_blocked(Path(task_dir), {
                "kind": "action_monitor",
                "reason": "monitor_blocked",
                "agent": agent_id,
                "role": review.get("role"),
                "findings": [
                    {"rule": item.get("rule"),
                     "category": item.get("category"),
                     "severity": item.get("severity")}
                    for item in (review.get("findings") or [])[:12]
                ],
                "requires_review": True,
            })
        except OSError:
            pass
    rules = ", ".join(str(item.get("rule") or "")
                      for item in (review.get("findings") or [])[:8])
    return "monitor_blocked: %s" % rules


class AgentError(RuntimeError):
    """A harness failed, timed out, or returned an unusable result."""


class HarnessCallError(AgentError):
    """One request failed, with the classification the retry policy needs.

    It stays an ``AgentError`` so every existing caller keeps working; the
    ``failure`` attribute is what decides retry, failover, or neither.
    """

    def __init__(self, failure: Failure):
        super().__init__(failure.detail or "%s failure" % failure.kind)
        self.failure = failure


# One board for the process: a provider that has failed three times in a row is
# skipped while its cooldown runs, so a dead free tier costs no request at all.
_HEALTH = HealthBoard()
_BUDGET = default_budget()


@dataclass
class AgentResult:
    agent_id: str
    phase: str
    text: str
    ok: bool = True
    backend: str = "offline"
    input_tokens: int = 0
    output_tokens: int = 0
    duration_ms: int = 0
    error: str = ""
    provider_id: str = ""
    attempts: int = 0
    meta: Dict[str, Any] = field(default_factory=dict)


_INVOCATION_SEQ = itertools.count(1)


def next_invocation_id(task_id: Any, agent_id: str, phase: str) -> str:
    """A unique, readable invocation id for one spawn."""
    return "%s.%s.%s.%d" % (task_id, agent_id, str(phase).lower(),
                            next(_INVOCATION_SEQ))


def _configured_providers() -> bool:
    """True when the operator has at least one usable saved provider record.

    Bundled policy rows (the local ollama/llama.cpp defaults and cloud presets
    whose key happens to be in the host environment) are not operator
    configuration by themselves. A saved record is configuration when it has an
    endpoint and model and either requires no key or its key resolves.
    """
    try:
        from adverge.routing import provider_store

        rows = provider_store.records()
    except Exception:  # noqa: BLE001 - an unreadable store is not configuration
        return False
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        base = str(row.get("base_url") or "").strip()
        model = str(row.get("model") or "").strip()
        if not model:
            models = row.get("models") or []
            if isinstance(models, list) and models:
                first = models[0]
                model = str(first.get("id") if isinstance(first, Mapping) else first or "").strip()
        if not base or not model:
            continue
        try:
            state = provider_store.key_state(row)
        except Exception:  # noqa: BLE001 - a key lookup failure is not readiness
            state = {"required": True, "state": "missing"}
        if state.get("required") and state.get("state") != "present":
            continue
        return True
    return False


def agent_mode() -> str:
    """The active spawn transport: explicit ``http``/``offline`` else ``auto``.

    An unset (or explicit ``auto``) variable resolves to ``http`` when the
    operator has configured a usable provider and ``offline`` otherwise. That
    makes an installed service call the real transport by default without
    forcing offline tests or a fresh install with no provider to hit the
    network. An explicit ``ADVERGE_AGENT_MODE`` always wins.
    """
    raw = os.environ.get("ADVERGE_AGENT_MODE", "").strip().lower()
    if raw in ("http", "offline"):
        return raw
    if raw not in ("", "auto"):
        return raw
    return "http" if _configured_providers() else "offline"


def spawn_agent(agent: Mapping[str, Any], phase: str, prompt: str, *,
                workspace: Path, task_id: str, prepared_text: Optional[str] = None,
                cost_tracker=None, timeout: int = 120,
                allowed_roots: Optional[list[Path]] = None,
                task_dir: Optional[Path] = None,
                config: Optional[Mapping[str, Any]] = None,
                query: str = "") -> AgentResult:
    """Run one agent turn and return its text.

    ``prepared_text`` is the offline draft. In http mode it is ignored and the
    prompt is sent to the harness backend.
    """
    started = time.monotonic()
    attempts: list[Attempt] = []
    route: Dict[str, Any] = {}
    workspace = enforce_workspace_permissions(Path(workspace), 0o700,
                                              allowed_roots=allowed_roots)
    agent_id = str(agent.get("id", "unknown"))
    mode = agent_mode()

    # PART 486: one pre-send rule for every AC prompt — payloads and credentials
    # never reach a model, a published window is fitted, an unpublished one is
    # bounded by the runaway guard. The agent row is the honest place a CLI
    # harness's window can be declared.
    prompt = _with_memory(prompt, task_dir)
    from adverge.runner import context_plan as _context_plan

    window = _context_plan.window_for_row(agent)
    field_cfg = _context_plan.field_options(config)
    use_field = bool(field_cfg.get("enabled") and task_dir is not None)
    prompt, _prompt_facts = _context_plan.prepare_prompt(
        prompt, window=window,
        memory_path=(_context_plan.memory_path_for(task_dir, config)
                     if use_field else None),
        query=str(query or ""), use_field=use_field,
        field_max_wells=int(field_cfg.get("max_wells", 12)),
        field_recall_k=int(field_cfg.get("recall_k", 4)))
    refusal = _monitor_spawn(agent_id, phase, prompt, (), config, task_dir)
    if refusal:
        return AgentResult(agent_id, phase, "", ok=False, backend=mode,
                           error=refusal,
                           duration_ms=int((time.monotonic() - started) * 1000),
                           meta={"monitor": "blocked"})

    # W4: one lifecycle per spawn. The window is the one the row publishes; an
    # unknown window is the conservative one-shot. Tokens are estimated from the
    # prompt and the result is the effect.
    # A scope must not manufacture the task directory: a caller that passes a
    # missing task_dir is reported about, not given a directory. Fall back to
    # the workspace's parent, which the spawn already owns.
    if task_dir is not None and Path(task_dir).exists():
        scope_root = Path(task_dir)
    else:
        scope_root = Path(workspace).parent
        if not scope_root.exists():
            scope_root = Path(workspace)
    scope = InvocationScope.begin(
        scope_root,
        task_id=str(task_id), invocation_id=next_invocation_id(task_id, agent_id, phase),
        harness=agent_id, phase=str(phase), window=window,
        goal="%s phase" % phase,
        constraints=("no silent fallback to offline when http was asked for",))
    context = scope.observe(prompt, tokens_est=estimate_prompt_tokens(prompt),
                            window=window)

    if mode == "http":
        try:
            text, tin, tout, attempts = _live_call(agent, prompt, timeout=timeout,
                                                   phase=phase, task_id=task_id,
                                                   task_dir=task_dir)
        except AgentError as exc:
            result = AgentResult(agent_id, phase, "", ok=False, backend="http",
                                 error=str(exc),
                                 duration_ms=int((time.monotonic() - started) * 1000),
                                 attempts=getattr(exc, "attempts", 0),
                                 meta={"route": getattr(exc, "route", {})})
            if cost_tracker is not None:
                cost_tracker.charge(agent_id, 0, 0, check_cap=False)
            result.meta.update({"invocation": scope.invocation_id,
                                "context_action": context.get("action")})
            scope.handoff(status="failed", pending=("retry or recover this spawn",))
            scope.complete(status="failed")
            return result
        backend = "http"
        answered = attempts[-1].provider_id if attempts else ""
        route = summarise(attempts)
    else:
        if prepared_text is None:
            raise AgentError("offline spawn requires prepared_text for %s" % agent_id)
        text = prepared_text
        tin = max(1, len(prompt) // 4)
        tout = max(1, len(text) // 4)
        backend = "offline"

    if cost_tracker is not None:
        cost_tracker.charge(agent_id, tin, tout)
    scope.effect("result", "%s:%s" % (agent_id, phase),
                 "%d chars, %d+%d tokens" % (len(text or ""), tin, tout))
    scope.complete(status="completed")
    result = AgentResult(agent_id=agent_id, phase=phase, text=text, ok=True,
                         backend=backend, input_tokens=tin, output_tokens=tout,
                         duration_ms=int((time.monotonic() - started) * 1000),
                         provider_id=answered if mode == "http" else "",
                         attempts=len(attempts) if mode == "http" else 0,
                         meta={"route": route} if mode == "http" else {})
    result.meta["invocation"] = scope.invocation_id
    result.meta["context_action"] = context.get("action")
    return result


def spawn_cli_agent(agent: Mapping[str, Any], phase: str, prompt: str, *,
                    cwd: Path, task_dir: Path, timeout: int = 1800,
                    cost_tracker=None,
                    config: Optional[Mapping[str, Any]] = None) -> AgentResult:
    """Run one CLI-harness turn in a caller-owned worktree (PART 379, T-SEQ-48).

    This is the spawn path `swarm_sequential` uses. It is deliberately *not*
    HTTP/offline: an agent that declares a CLI-harness path is a process, and a
    process that cannot start is an error — there is no silent fallback to the
    deterministic draft or to a live HTTP call. ``cwd`` is the step worktree, so
    the agent's edits are the chain's candidate; ``task_dir`` is the step record
    directory, where the agent writes its `message.txt`.

    Two paths, mirroring :func:`cli_harness.agent_spawn_mode`: ``exec`` is
    preferred and runs the argv with the prompt appended; a command-only row
    (no `exec`, non-empty `command`) runs as ``/bin/sh -lc <command>`` with the
    prompt on stdin. ``meta["spawn_mode"]`` names which one ran, and
    ``meta["command"]`` is the argv actually launched, so the step record can
    say which path it took. A command harness that ignores stdin is bounded by
    ``timeout``, not by a prompt acknowledgement this spawner cannot observe.

    ``ok`` is `exit == 0` and not timed out. ``meta`` carries ``exit_code``,
    ``timeout``, ``spawn_mode``, ``diff_stat`` and a capped stdout/stderr pair
    for `agent.log`.
    """
    from adverge.phases.cli_harness import (
        agent_spawn_mode, lease_wrap, run_in_worktree)

    agent_id = str(agent.get("id") or agent.get("harness") or "unknown")
    spawn_mode = agent_spawn_mode(agent)
    if spawn_mode == "command":
        launched = ["/bin/sh", "-lc", str(agent.get("command"))]
    else:
        launched = [str(part) for part in (agent.get("exec") or [])]
    # PART 392: the recorded command is the one actually launched, including the
    # lease wrapper a harness that declares `gpu_lease` runs under.
    launched, lease_mode = lease_wrap(launched, agent, timeout)
    task_dir = Path(task_dir)
    task_dir.mkdir(parents=True, exist_ok=True)
    # W4: the CLI chain is a spawn like any other. The window is unknown here,
    # so the reading is the conservative one-shot; a started process with an
    # exit code is the effect, and a start failure has none.
    # PART 486: the same pre-send rule for the CLI spawn path.
    prompt = _with_memory(prompt, task_dir)
    from adverge.runner import context_plan as _context_plan

    cli_window = _context_plan.window_for_row(agent)
    prompt, _prompt_facts = _context_plan.prepare_prompt(prompt, window=cli_window)
    refusal = _monitor_spawn(agent_id, phase, prompt, launched, config, task_dir)
    if refusal:
        result = AgentResult(
            agent_id=agent_id, phase=phase, text="", ok=False, backend="cli",
            error=refusal,
            duration_ms=int((time.monotonic() - started) * 1000),
            meta={"exit_code": None, "timeout": False, "diff_stat": "unknown",
                  "spawn_mode": spawn_mode, "command": launched,
                  "gpu_lease": lease_mode, "monitor": "blocked"})
        if cost_tracker is not None:
            try:
                cost_tracker.charge(agent_id, 0, 0, check_cap=False)
            except Exception:  # noqa: BLE001
                pass
        return result
    scope = InvocationScope.begin(
        task_dir, task_id=task_dir.name or "step",
        invocation_id=next_invocation_id(task_dir.name or "step", agent_id,
                                         str(phase)),
        harness=agent_id, phase=str(phase), window=cli_window,
        goal="%s phase (CLI chain)" % phase,
        constraints=("no silent fallback to offline or http", "step worktree"))
    scope.observe(prompt, window=cli_window)
    env = dict(agent.get("env") or {})
    env.setdefault("PEERFORGE_MESSAGE_PATH", str(task_dir / "message.txt"))
    env.setdefault("PEERFORGE_TASK_DIR", str(task_dir))
    tuned = dict(agent)
    tuned["env"] = env
    started = time.monotonic()
    try:
        outcome = run_in_worktree(
            tuned, prompt, cwd=Path(cwd),
            workspace_dir=task_dir / "workspace",
            timeout=max(1, int(timeout)), capture_diff=True)
    except (OSError, ValueError) as exc:
        result = AgentResult(
            agent_id=agent_id, phase=phase, text="", ok=False, backend="cli",
            duration_ms=int((time.monotonic() - started) * 1000),
            error="cli harness could not start: %s" % exc,
            meta={"exit_code": None, "timeout": False, "diff_stat": "unknown",
                  "spawn_mode": spawn_mode, "command": launched,
                  "gpu_lease": lease_mode, "spawn_error": True})
        if cost_tracker is not None:
            try:
                cost_tracker.charge(agent_id, 0, 0, check_cap=False)
            except Exception:  # noqa: BLE001 - accounting never masks a spawn error
                pass
        result.meta["invocation"] = scope.invocation_id
        scope.handoff(status="failed", pending=("retry this step",),
                      evidence=[{"error": str(result.error)[:200]}])
        scope.complete(status="failed")
        return result

    exit_code = int(outcome.get("exit_code", -1) or 0)
    timed_out = bool(outcome.get("timeout"))
    ok = exit_code == 0 and not timed_out
    if timed_out:
        error = "cli harness timed out after %ss" % timeout
        if spawn_mode == "command":
            error += " (a command harness that ignores stdin is bounded only by " \
                     "this timeout)"
    elif exit_code != 0:
        error = "cli harness exited %s" % exit_code
        tail = str(outcome.get("stderr") or outcome.get("stdout") or "").strip()
        if tail:
            error += ": " + tail[-400:]
    else:
        error = ""
    result = AgentResult(
        agent_id=agent_id, phase=phase,
        text=str(outcome.get("stdout") or ""), ok=ok, backend="cli",
        duration_ms=int(outcome.get("duration_ms")
                        or (time.monotonic() - started) * 1000),
        error=error,
        meta={
            "exit_code": exit_code,
            "timeout": timed_out,
            "spawn_mode": spawn_mode,
            "diff_stat": str(outcome.get("diff_stat") or "unknown"),
            "stdout": str(outcome.get("stdout") or ""),
            "stderr": str(outcome.get("stderr") or ""),
            "command": launched,
            "gpu_lease": str(outcome.get("gpu_lease") or lease_mode),
            "message_path": str(task_dir / "message.txt"),
        })
    if cost_tracker is not None:
        try:
            cost_tracker.charge(agent_id, 0, 0, check_cap=False)
        except Exception:  # noqa: BLE001 - accounting never masks a harness result
            pass
    result.meta["invocation"] = scope.invocation_id
    if ok:
        scope.effect("cli_step", str(task_dir),
                     "exit=%d, %s" % (exit_code,
                                      str(result.meta.get("diff_stat") or "unknown")))
        scope.complete(status="completed")
    else:
        scope.handoff(status="failed", pending=("retry or recover this step",),
                      evidence=[{"error": str(error)[:200]}])
        scope.complete(status="failed")
    _emit(task_dir, "cli_harness_finished", agent=agent_id, phase=phase,
          exit_code=exit_code, timeout=timed_out, ok=ok, spawn_mode=spawn_mode)
    return result


def _emit(task_dir: Optional[Path], event_type: str, **payload: Any) -> None:
    """Telemetry is best-effort and never creates the directory it reports into."""
    if task_dir is None:
        return
    try:
        if not Path(task_dir).is_dir():
            return
        from adverge.events import emit
        emit(task_dir, event_type, **payload)
    except Exception:
        return


def _live_call(agent: Mapping[str, Any], prompt: str, *, timeout: int, phase: str,
               task_id: str, task_dir: Optional[Path]
               ) -> tuple[str, int, int, list[Attempt]]:
    """One agent turn, with the patience its ``retry_behavior`` names.

    A transient failure is retried on the same provider under the policy's
    backoff; a provider fault (401/402/403) moves to the next provider at once;
    a caller error (400/404/413) moves nowhere, because the payload is what
    failed and another provider would refuse it too.

    Providers are tried in the operator's record order. The substitution and
    the exhaustion are both events, and the attempt list comes back to the
    caller so a failed turn still records what was tried.
    """
    route_error = str(agent.get("_route_error") or "").strip()
    if route_error:
        # A route the readiness pass refused sends no request, so it is not an
        # attempt either: the turn fails with the reason and nothing is spent.
        raise HarnessCallError(Failure(KIND_PROTOCOL,
                                       "route cannot dispatch: " + route_error))
    policy = policy_for(agent.get("retry_behavior"))
    own_id = str(agent.get("_route_id") or agent.get("id") or "")
    queue: list[tuple[str, Dict[str, Any]]] = [(own_id, dict(agent))]
    attempts: list[Attempt] = []
    last: Optional[Failure] = None
    candidates_loaded = False

    index = 0
    while index < len(queue):
        provider_id, current = queue[index]
        index += 1
        if provider_id and not _HEALTH.allows(provider_id):
            # A provider whose circuit is open costs no request; move on to the
            # fallback list rather than failing the turn on a known-bad route.
            if not candidates_loaded:
                candidates_loaded = True
                queue.extend(candidate_agents(agent, exclude=[own_id]))
            continue
        provider_attempt = 0
        while provider_attempt < policy.attempts:
            provider_attempt += 1
            started = time.monotonic()
            try:
                # Pace this provider before spending a request on it: the pool mixes
                # a 100 t/s provider with a 20 t/s one, and the agents do not know
                # which one they were mapped to.
                with _BUDGET.slot(provider_id or "unknown",
                                  tokens=estimate_tokens(prompt)):
                    text, tin, tout = _http_completion(current, prompt, timeout=timeout)
            except HarnessCallError as exc:
                failure = exc.failure
                attempts.append(Attempt(provider_id, len(attempts) + 1, False, failure,
                                        int((time.monotonic() - started) * 1000),
                                        failure.retry_after_s))
                if failure.retryable:
                    _HEALTH.record(provider_id, False)
                if failure.kind == KIND_HTTP and failure.status == 429:
                    # A rate limit narrows this provider's window, so the next round
                    # starts at a rate the provider already accepted.
                    _BUDGET.note_rate_limit(provider_id or "unknown")
                last = failure
                if failure.transient and provider_attempt < policy.attempts:
                    time.sleep(delay_for(policy, provider_attempt - 1, failure))
                    continue
                break
            _HEALTH.record(provider_id, True)
            _BUDGET.note_success(provider_id or "unknown")
            attempts.append(Attempt(provider_id, len(attempts) + 1, True,
                                    duration_ms=int((time.monotonic() - started) * 1000)))
            route = summarise(attempts)
            _record_route(task_dir, agent, phase, route, True)
            if route["substituted"]:
                _emit(task_dir, "route.substituted", task_id=task_id, phase=phase,
                      agent=str(agent.get("id")),
                      message="answered by %s after %d attempt(s)"
                              % (route["answered_by"], route["attempts"]),
                      **route)
            return text, tin, tout, attempts

        if last is None or not last.retryable:
            break
        if not candidates_loaded:
            candidates_loaded = True
            queue.extend(candidate_agents(agent, exclude=[own_id]))
        if index >= len(queue):
            break

    route = summarise(attempts)
    _record_route(task_dir, agent, phase, route, False)
    _emit(task_dir, "route.exhausted", task_id=task_id, phase=phase,
          agent=str(agent.get("id")),
          message="no provider answered after %d attempt(s)" % len(attempts),
          **route)
    error = AgentError("all providers failed for agent %s after %d attempt(s): %s"
                       % (agent.get("id"), len(attempts), _describe(last)))
    error.attempts = len(attempts)
    error.route = route
    raise error


def _record_route(task_dir: Optional[Path], agent: Mapping[str, Any], phase: str,
                  route: Mapping[str, Any], ok: bool) -> None:
    """Write which provider answered this turn into the task's own record.

    The event stream says it as well, but an event is read in order by a human; this
    file is what a receipt or a post-mortem reads per agent. It is written only into a
    task directory that exists, so a caller with nowhere to put it creates nothing.
    """
    if task_dir is None:
        return
    target = Path(task_dir)
    if not target.is_dir():
        return
    row = {"agent": str(agent.get("id") or ""),
           "phase": str(phase or ""),
           "answered_by": str(route.get("answered_by") or ""),
           "attempts": int(route.get("attempts") or 0),
           "substituted": bool(route.get("substituted")),
           "ok": bool(ok),
           "providers": list(route.get("providers") or [])}
    try:
        with (target / "route.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
    except OSError:  # a read-only task dir must not fail a served turn
        return


def _describe(failure: Optional[Failure]) -> str:
    """One line an operator can act on: the status, then the server's words."""
    if failure is None:
        return "no provider available"
    if failure.kind == KIND_HTTP and failure.status:
        return "HTTP %s%s" % (failure.status,
                              (": " + failure.detail) if failure.detail else "")
    return "%s: %s" % (failure.kind, failure.detail or "failed")


def _retry_after_seconds(exc: Any) -> float:
    """The server's own Retry-After when it states one (seconds form only)."""
    try:
        raw = exc.headers.get("Retry-After") if exc.headers else None
    except Exception:
        return 0.0
    if not raw:
        return 0.0
    try:
        return max(0.0, float(str(raw).strip()))
    except (TypeError, ValueError):
        return 0.0


def _join(base: str, suffix: str) -> str:
    return str(base or "").rstrip("/") + "/" + suffix.lstrip("/")


def _messages_url(base: str) -> str:
    clean = str(base or "").rstrip("/")
    if clean.endswith("/messages"):
        return clean
    if clean.endswith("/v1"):
        return clean + "/messages"
    return clean + "/v1/messages"


def _lease_for(base: str, timeout: float):
    """The shared GPU lease for a local endpoint, or a null context."""
    import contextlib

    try:
        from scripts import gpu_lease
    except Exception:  # noqa: BLE001 - the package ships scripts/ but a checkout may not
        try:
            import gpu_lease  # type: ignore
        except Exception:
            return contextlib.nullcontext()
    try:
        return gpu_lease.for_url(base, timeout=max(1.0, float(timeout)))
    except Exception as exc:  # noqa: BLE001 - a lease refusal is a timeout
        if type(exc).__name__ == "LeaseTimeout":
            raise HarnessCallError(Failure(
                KIND_TIMEOUT, "GPU lease timeout: %s" % exc)) from exc
        return contextlib.nullcontext()


def _http_completion(agent: Mapping[str, Any], prompt: str, *,
                     timeout: int) -> tuple[str, int, int]:
    """One live completion over the protocol the route declares.

    The key is resolved through the provider seam (stored first, then the named
    environment). A missing key is a hard error, never an offline fallback. The
    three protocols are the three the settings form offers; an unknown protocol
    fails closed rather than guessing an endpoint.
    """
    from adverge.routing.provider_store import resolve_agent_key

    route_error = str(agent.get("_route_error") or "").strip()
    if route_error:
        # The readiness gate refuses a route it can see is broken; this is the
        # dispatch-time backstop for a record that vanished between the two.
        raise HarnessCallError(Failure(KIND_PROTOCOL, "route cannot dispatch: " + route_error))
    protocol = str(agent.get("api_protocol") or "openai-chat").strip().lower()
    api_key = resolve_agent_key(agent)
    key_env = str(agent.get("api_key_env") or "")
    key_required = bool(agent.get("key_required",
                                  bool(key_env or agent.get("_credential_id"))))
    if not api_key and key_required:
        raise AgentError("missing API key env %s for live agent %s"
                         % (key_env or "(stored)", agent.get("id")))
    base = str(agent.get("api_base") or "").strip()
    model = str(agent.get("api_backend") or "").strip()
    if not base or not model:
        raise HarnessCallError(Failure(
            KIND_PROTOCOL,
            "route_unavailable: agent %s has no resolved model/endpoint route"
            % (agent.get("id") or "unknown")))
    max_tokens = int(agent.get("max_tokens") or 4096)
    max_tokens_ceiling = 32768
    headers = {"Content-Type": "application/json"}

    if protocol in ("openai-chat", "openai-responses"):
        if api_key:
            headers["Authorization"] = "Bearer %s" % api_key
        if protocol == "openai-responses":
            url = _join(base, "responses")
        else:
            url = _join(base, "chat/completions")
    elif protocol == "anthropic-messages":
        url = _messages_url(base)
        if api_key:
            headers["x-api-key"] = api_key
        headers["anthropic-version"] = "2023-06-01"
    else:
        raise AgentError("unknown API protocol %r for agent %s"
                         % (protocol, agent.get("id")))

    def _request(budget: int):
        if protocol == "openai-responses":
            payload_body = {
                "model": model,
                "input": [{"role": "user", "content": [
                    {"type": "input_text", "text": prompt}]}],
                "max_output_tokens": budget,
                "stream": False,
            }
        elif protocol == "anthropic-messages":
            payload_body = {
                "model": model,
                "max_tokens": budget,
                "messages": [{"role": "user", "content": prompt}],
            }
        else:
            payload_body = {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
                "max_tokens": budget,
                "stream": False,
            }
        body = json.dumps(payload_body).encode("utf-8")
        return urllib.request.Request(url, data=body, method="POST",
                                      headers=headers)

    def _truncated(payload: Mapping[str, Any]) -> bool:
        if protocol == "anthropic-messages":
            return str(payload.get("stop_reason") or "") == "max_tokens"
        if protocol == "openai-responses":
            if str(payload.get("status") or "") == "incomplete":
                return True
            details = payload.get("incomplete_details")
            return (isinstance(details, Mapping)
                    and str(details.get("reason") or "") == "max_output_tokens")
        choices = payload.get("choices") or []
        if choices and isinstance(choices[0], Mapping):
            return str(choices[0].get("finish_reason") or "") == "length"
        return False

    payload: Mapping[str, Any] = {}
    for attempt in range(4):
        request = _request(max_tokens)
        try:
            with _lease_for(base, timeout):
                with urllib.request.urlopen(request, timeout=timeout) as response:
                    raw = response.read()
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                detail = exc.read(300).decode("utf-8", errors="replace").strip()
            except OSError:
                detail = ""
            raise HarnessCallError(Failure(KIND_HTTP, "HTTP %s%s" % (
                exc.code, (": " + detail) if detail else ""),
                status=int(exc.code or 0),
                retry_after_s=_retry_after_seconds(exc))) from exc
        except (urllib.error.URLError, TimeoutError, OSError,
                http.client.HTTPException) as exc:
            reason = getattr(exc, "reason", exc)
            timed_out = isinstance(reason, TimeoutError) or isinstance(exc, TimeoutError)
            raise HarnessCallError(Failure(KIND_TIMEOUT if timed_out else KIND_NETWORK,
                                           str(exc))) from exc
        try:
            payload = json.loads(raw.decode("utf-8"))
        except ValueError as exc:
            raise HarnessCallError(Failure(KIND_PROTOCOL,
                                           "harness call returned non-JSON")) from exc
        if not _truncated(payload):
            break
        if attempt >= 3 or max_tokens >= max_tokens_ceiling:
            raise HarnessCallError(Failure(
                KIND_PROTOCOL,
                "completion truncated at max_tokens=%d after %d attempt(s)"
                % (max_tokens, attempt + 1)))
        max_tokens = min(max_tokens_ceiling, max(2048, max_tokens * 2))

    try:
        if protocol == "anthropic-messages":
            blocks = payload.get("content") or []
            text = "".join(str(block.get("text", "")) for block in blocks
                           if isinstance(block, dict) and block.get("type") == "text")
            if not text and blocks:
                text = "".join(str(block.get("text", "")) for block in blocks
                               if isinstance(block, dict))
            usage = payload.get("usage") or {}
            return (str(text), int(usage.get("input_tokens", 0) or 0),
                    int(usage.get("output_tokens", 0) or 0))
        if protocol == "openai-responses":
            text = payload.get("output_text")
            if not text:
                chunks = []
                for item in payload.get("output") or []:
                    for block in ((item.get("content") or [])
                                  if isinstance(item, dict) else []):
                        if isinstance(block, dict):
                            chunks.append(str(block.get("text", "")))
                text = "".join(chunks)
            usage = payload.get("usage") or {}
            return (str(text), int(usage.get("input_tokens", 0) or 0),
                    int(usage.get("output_tokens", 0) or 0))
        text = payload["choices"][0]["message"]["content"]
        usage = payload.get("usage", {})
        return (str(text), int(usage.get("prompt_tokens", 0)),
                int(usage.get("completion_tokens", 0)))
    except (KeyError, IndexError, TypeError) as exc:
        raise HarnessCallError(Failure(KIND_PROTOCOL,
                                       "malformed completion payload: %s" % exc)) from exc
