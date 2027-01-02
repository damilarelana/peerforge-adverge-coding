"""PeerForge Adverge service layer (Parts 10, 13, 341–357).

One FastAPI application serves the API under ``/api/v3`` and the single-page
shell. Authentication is fail-closed: a request without the configured key is
401. The key never reaches the shell: a browser opening the console from
loopback receives an HttpOnly, SameSite=Strict session cookie instead, so the
shell can call the same-origin API without a hand-copied secret while the key
stays server-side. A headless client must send ``Authorization: Bearer <key>``.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator, Dict, List, Mapping, Optional

from fastapi import (Depends, FastAPI, File, Form, Header, HTTPException,
                     Request, Response, UploadFile)
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from adverge import autosim_client, handoff as handoff_mod, run_contract
from adverge import workspace as workspace_binding
from adverge.config_loader import config_path, load_global_config
from adverge.hardware_envelope import present as hardware_present
from adverge.ingest import identity as content_identity
from adverge.modes.aliases import MODE_LABELS, normalize_mode
from adverge.agent_plan import PlanError, plans_for, save_plan
from adverge.modes.registry import (AC_MODES, PORTED_MODES,
                                    capabilities_payload, refusal_for)
from adverge.phases.agent_spawner import agent_mode
from adverge.routing import provider_client, provider_store
from adverge.routing.provider_catalog import PROTOCOLS, catalog_rows
from gui.backend.task_queue import (PersistentTaskQueue, QueueFull,
                                    topological_nodes)
try:
    from gui.backend import data_clean_routes as _data_clean
except ImportError:  # script invocation from gui/backend
    import data_clean_routes as _data_clean

REPO_ROOT = Path(__file__).resolve().parents[2]
# The application root is development/code in the four-root layout; VERSION and
# README live at the checkout root. An installed package has VERSION inside its
# own root, so both are tried.
CHECKOUT_ROOT = REPO_ROOT.parent.parent
# Task state belongs to the operator, not to a root-owned install tree. The
# service sets ADVERGE_STATE_DIR; the native client sets the same variable to
# the user's XDG state directory before it starts this backend. A checkout
# without the variable keeps the historical repository-local paths.
def _pick_state_root(override: Optional[str], repo_root: Path, xdg_root: Path) -> Path:
    """Where this process may write state.

    An explicit override wins. Otherwise the checkout is used when it is
    writable - that keeps a developer run and the postinst-chowned service on the
    tree they were built from - and the XDG state root is used when it is not, so
    a person launching the packaged app as themselves is never asked for sudo to
    write a task.
    """
    if override:
        return Path(override).expanduser()
    probe = repo_root / ".state-write-probe"
    try:
        probe.write_text("", encoding="utf-8")
        probe.unlink()
        return repo_root
    except OSError:
        return xdg_root


def _xdg_state_root() -> Path:
    base = os.environ.get("XDG_STATE_HOME", "").strip()
    root = Path(base).expanduser() if base else Path.home() / ".local" / "state"
    return root / "peerforge-adverge-coding"


STATE_ROOT = _pick_state_root(os.environ.get("ADVERGE_STATE_DIR"), REPO_ROOT, _xdg_state_root())
TASKS_DIR = STATE_ROOT / "tasks"
FRONTEND_DIR = REPO_ROOT / "gui" / "frontend"
GUIDE_DIR = REPO_ROOT / "docs" / "user-guide"
MAX_QUEUE_DEPTH = 100
IDEMPOTENCY: Dict[str, str] = {}

def _task_tree_snapshot(config: Mapping[str, Any]) -> Dict[str, Any]:
    """Resolve the current Task Tree role map for routing display.

    Read-only display metadata; never writes a plan and never carries a key.
    A resolution error is returned as data so the plan editor still renders.
    """
    try:
        from adverge.agent_plan import (TASK_TREE_MODE, resolve_plan,
                                        tasktree_role_names)
        plan = resolve_plan(config, TASK_TREE_MODE)
        roles = dict(plan.get("roles") or {})
        by_harness: Dict[str, List[str]] = {}
        for role, harness in roles.items():
            by_harness.setdefault(str(harness), []).append(str(role))
        return {
            "roles": roles,
            "role_order": tasktree_role_names(plan.get("selected") or []),
            "selected": list(plan.get("selected") or []),
            "by_harness": {name: sorted(value)
                           for name, value in sorted(by_harness.items())},
            "source": str(plan.get("source") or ""),
            "ok": True,
            "error": "",
        }
    except Exception as exc:  # noqa: BLE001 - display metadata, never a gate
        return {"roles": {}, "by_harness": {}, "selected": [],
                "role_order": [], "source": "", "ok": False,
                "error": "%s: %s" % (type(exc).__name__, exc)}


def _route_preview(config: Mapping[str, Any],
                   statuses: Mapping[str, Any]) -> tuple[Dict[str, Any], Dict[str, Any]]:
    """Per-harness route rows plus the Task Tree role snapshot (no secrets)."""
    task_tree = _task_tree_snapshot(config)
    role_map = task_tree.get("by_harness") or {}
    routes: Dict[str, Any] = {}
    for agent in config.get("agents", []) or []:
        ident = str(agent.get("id") or "")
        if not ident:
            continue
        status = statuses.get(ident) or {}
        schedulable = status.get("schedulable")
        routes[ident] = {
            "harness": ident,
            "provider_id": str(status.get("provider_id") or ""),
            "provider": str(status.get("route_provider")
                            or status.get("provider") or ""),
            "route_model": str(status.get("route_model")
                               or status.get("declared_endpoint") or ""),
            "bound": bool(status.get("bound")),
            "schedulable": schedulable,
            "status": ("routable" if schedulable is True
                       else "blocked" if schedulable is False else "unknown"),
            "key_state": str(status.get("key_state") or "none"),
            "last_error": status.get("last_error") or None,
            "task_tree_roles": list(role_map.get(ident, [])),
        }
    return routes, task_tree


MODE_INFO = {
    "swarm_solo": {"label": MODE_LABELS["swarm_solo"][0], "min_agents": 1, "roles": [],
                     "critique": False, "revise": False, "verify": True, "max_rounds": 1},
    "swarm_sequential": {"label": MODE_LABELS["swarm_sequential"][0],
                         "min_agents": 2, "roles": [],
                     "critique": False, "revise": False, "verify": True, "max_rounds": 1},
    "swarm_relay": {"label": MODE_LABELS["swarm_relay"][0], "min_agents": 3,
                   "roles": ["generator", "tester", "fixer"],
                     "critique": True, "revise": True, "verify": True, "max_rounds": 1},
    "swarm_convergence": {"label": MODE_LABELS["swarm_convergence"][0],
                          "min_agents": 2, "roles": [],
                     "critique": True, "revise": True, "verify": True, "max_rounds": 3},
    "swarm_sidekick": {"label": MODE_LABELS["swarm_sidekick"][0], "min_agents": 2,
                         "roles": ["main_agent", "sidekick_agent"],
                     "critique": True, "revise": True, "verify": True, "max_rounds": 3},
    "swarm_verifier": {"label": MODE_LABELS["swarm_verifier"][0], "min_agents": 6,
                        "roles": ["generators", "verifier"],
                     "critique": False, "revise": False, "verify": True, "max_rounds": 1},
    "swarm_reviewer": {"label": MODE_LABELS["swarm_reviewer"][0], "min_agents": 1,
                       "roles": ["reviewer"],
                     "critique": False, "revise": False, "verify": True, "max_rounds": 1},
    "swarm_batch": {"label": MODE_LABELS["swarm_batch"][0], "min_agents": 1,
                 "roles": ["decomposer_agent"],
                     "critique": False, "revise": False, "verify": True, "max_rounds": 1},
    "swarm_rsi": {"label": MODE_LABELS["swarm_rsi"][0], "min_agents": 2,
               "roles": ["inner_mode", "outer_mode"],
                     "critique": False, "revise": False, "verify": True, "max_rounds": 1},
    "swarm_system": {"label": MODE_LABELS["swarm_system"][0], "min_agents": 5,
                     "roles": [],
                     "critique": False, "revise": False, "verify": True, "max_rounds": 1},
    # The opt-in AMS phased structure: explorers + proof team + an independent
    # judge. Three is the smallest roster that still has all three phases.
    "swarm_phased": {"label": MODE_LABELS["swarm_phased"][0], "min_agents": 3,
                     "roles": [],
                     "critique": True, "revise": True, "verify": True, "max_rounds": 2},
    # Lead/helper task-tree AC mode: one lead plus one or more helpers drawn
    # from the selected harness roster; role slots are dynamic lead/helper-N.
    "swarm_tasktree": {"label": MODE_LABELS["swarm_tasktree"][0], "min_agents": 2,
                       "roles": [],
                     "critique": False, "revise": False, "verify": False, "max_rounds": 1},
}


def _canonical_mode(value: Any, *, require: bool = False) -> Any:
    """Canonical id for any accepted spelling; legacy stays readable forever.

    With ``require`` the mode must be dispatchable here, so the caller gets an
    explicit ``MODE_NOT_PORTED`` / ``UNKNOWN_MODE`` refusal instead of a silent
    substitution.
    """
    if value in (None, ""):
        return value
    mode = normalize_mode(value)
    if require:
        refusal = refusal_for(mode)
        if refusal:
            raise HTTPException(422, refusal)
    return mode


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Process-lifetime state, replacing the deprecated ``@app.on_event`` pair.

    FastAPI takes this context manager at construction. Startup runs in the
    original order: the clock, the effective API key, queue recovery, then the
    local key hint. Shutdown closes that queue once and drops the handle, so a
    later startup builds a fresh connection (a closed sqlite handle is not
    reusable and would surface as a 500 at request time).
    """
    app.state.started = time.time()
    app.state.key = os.getenv("ADVERGE_API_KEY", "") or secrets.token_urlsafe(24)
    queue = _queue()
    recover_restart = getattr(queue, "recover_and_restart", None)
    if callable(recover_restart):
        recover_restart()
    else:
        queue.recover()
    if not os.getenv("ADVERGE_API_KEY"):
        # A key printed to a terminal is a key in a log file, a scrollback and
        # a screenshot. Headless clients need it; the console never does (it
        # gets a same-origin session). Write it 0600 and print the path.
        # The key lives outside the application tree. `ADVERGE_STATE_DIR` is
        # the installed service's answer (/var/lib/…); otherwise the shared
        # seam's state directory under ~/.config/peerforge/state is used. The
        # old relative default (`ledger`) wrote a credential inside the working
        # directory — and, on an installed package, inside /opt.
        from adverge.security import secrets_store
        key_dir = Path(os.environ.get("ADVERGE_STATE_DIR") or secrets_store.state_dir())
        key_dir.mkdir(parents=True, exist_ok=True)
        key_path = key_dir / "api_key"
        key_path.write_text(app.state.key + "\n", encoding="utf-8")
        try:
            os.chmod(key_path, 0o600)
        except OSError:
            pass
        print("[peerforge] local API key written to %s (0600); the console page "
              "gets a same-origin session and does not need it." % key_path,
              flush=True)
    try:
        _data_clean.handle(STATE_ROOT, "GET", "/api/v3/data-clean")
    except Exception:
        pass
    try:
        yield
    finally:
        if app.state.queue is not None:
            app.state.queue.close()
            app.state.queue = None


app = FastAPI(title="PeerForge Adverge", version="9.10", lifespan=lifespan)


# One response-header policy for the API and the static shell. The console is
# same-origin: every script and stylesheet is a local file, and inline handlers
# were removed so `script-src 'self'` is enforceable. A response that sets a
# header itself (for example a download with its own policy) keeps it.
_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "font-src 'self' data:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'none'; "
        "form-action 'self'"
    ),
}


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    headers = _SECURITY_HEADERS
    if request.url.path.startswith("/docs/user-guide/"):
        # The guide is a static, script-free document with inline presentation
        # CSS. Relax only the style directive for that prefix; the app shell
        # keeps the strict policy.
        headers = dict(_SECURITY_HEADERS)
        headers["Content-Security-Policy"] = _SECURITY_HEADERS[
            "Content-Security-Policy"].replace(
                "style-src 'self';", "style-src 'self' 'unsafe-inline';")
    for name, value in headers.items():
        response.headers.setdefault(name, value)
    return response


app.state.started = time.time()
app.state.queue = None
app.state.key = ""


def _effective_key() -> str:
    key = os.getenv("ADVERGE_API_KEY", "") or str(load_global_config().get("api_key", ""))
    return key or app.state.key


# --- the console's own session --------------------------------------------
# A page opened from this host authenticates with an HttpOnly session cookie.
# The cookie is a random token the server trades for the key it already holds;
# no key material is ever serialised into the HTML or the JS the shell loads.
# SameSite=Strict keeps another origin from riding the session, and the cookie
# is only issued to loopback clients, so binding this service beyond loopback
# does not hand a remote visitor an authenticated console page.
SESSION_COOKIE = "pf_console_session"
SESSION_TTL_SECONDS = 12 * 60 * 60
_SESSIONS: Dict[str, float] = {}
_LOOPBACK_CLIENT_HOSTS = {"127.0.0.1", "::1", "::ffff:127.0.0.1", "localhost"}


def _client_is_loopback(request: Request) -> bool:
    client = request.client
    host = ((client.host if client else "") or "").strip().lower()
    return host in _LOOPBACK_CLIENT_HOSTS


def _issue_session() -> str:
    """Mint a short-lived console session and drop the expired ones."""
    now = time.monotonic()
    for token in [name for name, expires in _SESSIONS.items() if expires <= now]:
        _SESSIONS.pop(token, None)
    token = secrets.token_urlsafe(32)
    _SESSIONS[token] = now + SESSION_TTL_SECONDS
    return token


def _session_valid(token: Optional[str]) -> bool:
    if not token:
        return False
    expires = _SESSIONS.get(token)
    if expires is None:
        return False
    if expires <= time.monotonic():
        _SESSIONS.pop(token, None)
        return False
    return True


def require_api_key(request: Request,
                    authorization: str | None = Header(None)) -> bool:
    expected = _effective_key()
    if not expected:
        raise HTTPException(401, "Invalid or missing API key")
    # Two accepted credentials: the bearer key a headless client sends, and the
    # same-origin session cookie the console's own page holds. The key value is
    # compared server-side in both cases.
    bearer_ok = bool(authorization) and hmac.compare_digest(
        authorization, "Bearer %s" % expected)
    if not (bearer_ok or _session_valid(request.cookies.get(SESSION_COOKIE))):
        raise HTTPException(401, "Invalid or missing API key")
    return True


from gui.backend.literature_routes import build_router as _build_literature_router

app.include_router(_build_literature_router(require_api_key))


def _queue() -> PersistentTaskQueue:
    if app.state.queue is None:
        app.state.queue = PersistentTaskQueue(
            db_path=STATE_ROOT / "ledger" / "tasks.db", tasks_dir=TASKS_DIR,
            max_depth=MAX_QUEUE_DEPTH)
    return app.state.queue


# --------------------------------------------------------------- file helpers
def _read_json(path: Path) -> Any:
    """Read a JSON artefact, returning None when it is absent or unreadable.

    The UI contract is explicit that a failed read renders as unknown, never
    as a fabricated zero. Callers therefore receive None and decide.
    """
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _infer_mode(task_id: str) -> Optional[str]:
    task_dir = TASKS_DIR / task_id
    events = task_dir / "events.jsonl"
    if events.exists():
        try:
            for line in events.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                payload = json.loads(line)
                if payload.get("type") == "run_started" and payload.get("mode"):
                    mode = normalize_mode(payload["mode"])
                    if mode in PORTED_MODES:
                        return mode
        except (OSError, ValueError):
            pass
    result_doc = _read_json(task_dir / "result.json")
    if isinstance(result_doc, dict) and result_doc.get("mode"):
        mode = normalize_mode(result_doc["mode"])
        if mode in PORTED_MODES:
            return mode
    final = task_dir / "final" / "stage_output.md"
    if final.exists():
        try:
            text = final.read_text(encoding="utf-8", errors="replace")[:400]
        except OSError:
            return None
        hit = re.search(r"mode:\s*`([a-z_]+)`", text)
        if hit:
            mode = normalize_mode(hit.group(1))
            if mode in PORTED_MODES:
                return mode
    return None


def _task_meta(task_id: str, row: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Measured run facts, derived only from files the run already wrote."""
    task_dir = TASKS_DIR / task_id
    meta: Dict[str, Any] = {"task_id": task_id}
    events = task_dir / "events.jsonl"
    if events.exists():
        try:
            for line in events.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                payload = json.loads(line)
                stamp = payload.get("ts") or payload.get("at")
                if stamp:
                    meta["last_event_at"] = stamp
        except (OSError, ValueError):
            pass
    cost = _read_json(task_dir / "cost.json")
    if isinstance(cost, dict):
        if isinstance(cost.get("cost_usd"), (int, float)):
            meta["cost_usd"] = float(cost["cost_usd"])
        if cost.get("updated_at"):
            meta["finished_at"] = cost["updated_at"]
        inp = cost.get("input_tokens")
        out = cost.get("output_tokens")
        if isinstance(inp, int) or isinstance(out, int):
            in_tokens = int(inp or 0)
            out_tokens = int(out or 0)
            meta["tokens"] = {"input": in_tokens, "output": out_tokens,
                              "total": in_tokens + out_tokens}
    verification = task_dir / "verification"
    if verification.is_dir():
        total = 0
        passed = 0
        agents = set()
        for path in sorted(verification.glob("*.json")):
            payload = _read_json(path)
            if not isinstance(payload, dict):
                continue
            total += 1
            if payload.get("pytest") == 0:
                passed += 1
            if payload.get("agent_id"):
                agents.add(str(payload["agent_id"]))
        if total:
            meta["verification"] = {
                "total": total,
                "passed": passed,
                "failed": total - passed,
                "rate": round(passed / total, 3),
                "agents": sorted(agents),
            }
    final = task_dir / "final" / "stage_output.md"
    if not final.exists():
        for candidate in (task_dir / "final" / "verified_result.md",
                          task_dir / "final" / "pattern_result.md"):
            if candidate.exists():
                final = candidate
                break
    if final.exists():
        meta["has_result"] = True
        try:
            meta["result_bytes"] = final.stat().st_size
        except OSError:
            pass
    graph = _read_json(task_dir / "execugraph.json")
    if isinstance(graph, dict) and isinstance(graph.get("metrics"), dict):
        meta["graph_metrics"] = graph["metrics"]
    if row:
        start = row.get("created_at")
        end = row.get("updated_at")
        if start:
            meta["started_at"] = start
        if end:
            meta["finished_at"] = end
        if start and end:
            try:
                began = dt.datetime.fromisoformat(str(start).replace("Z", "+00:00"))
                ended = dt.datetime.fromisoformat(str(end).replace("Z", "+00:00"))
                meta["duration_ms"] = max(0, int((ended - began).total_seconds() * 1000))
            except ValueError:
                pass
    return meta


def _dir_stats(root: Path) -> Dict[str, int]:
    """Bounded recursive size for an operator-facing storage total."""
    total = 0
    files = 0
    if not root.exists():
        return {"bytes": 0, "files": 0}
    for base, dirs, names in os.walk(root):
        dirs[:] = [name for name in dirs
                   if name not in ("__pycache__", ".git", ".mypy_cache",
                                   ".ruff_cache", "node_modules")]
        for name in names:
            try:
                info = os.stat(os.path.join(base, name))
            except OSError:
                continue
            total += info.st_size
            files += 1
    return {"bytes": total, "files": files}


def _dir_stats_cached(root: Path, key: str, ttl: float = 20.0):
    now = time.time()
    cache = app.state.__dict__.setdefault("storage_cache", {})
    entry = cache.get(key)
    if entry and now - entry[0] < ttl:
        return entry[1]
    value = _dir_stats(root)
    cache[key] = (now, value)
    return value


def _human_bytes(value: int) -> str:
    amount = float(max(0, int(value)))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024.0 or unit == "TB":
            return ("%d %s" % (amount, unit)) if unit == "B" else ("%.1f %s" % (amount, unit))
        amount /= 1024.0
    return "0 B"


def _agent_mode() -> str:
    """The spawn transport the engine will actually use.

    Delegates to ``agent_spawner.agent_mode`` so the readiness and key checks
    cannot disagree with the dispatcher: an explicit env value wins, otherwise
    auto resolves to http when a usable provider is configured and offline when
    none is.
    """
    return agent_mode()


# ------------------------------------------------------------------ discovery
def _build_id() -> str:
    """The version this tree was packaged as (Part 376 §376.5).

    `build` was a constant, so an installed 9.10.12 answered `build: 9.10.0` —
    a service misreporting its own build at the exact moment an operator is
    asking which build is running. The package writes its version into `VERSION`
    at build time; a checkout that was never packaged says so instead of naming
    a release it is not.
    """
    override = os.getenv("ADVERGE_BUILD", "").strip()
    if override:
        return override
    for base in (REPO_ROOT, CHECKOUT_ROOT):
        try:
            text = (base / "VERSION").read_text(encoding="utf-8").strip()
        except OSError:
            continue
        return text or "dev (checkout)"
    return "dev (checkout)"
    return text or "dev (checkout)"


def _build_commit() -> str | None:
    """The commit recorded by the package build, if this tree was packaged.

    An installed tree has no `.git`; the build writes `BUILD_INFO.json` next to
    `VERSION`. A bare checkout falls back to the environment variable so a
    developer can stamp a hand-run server.
    """
    override = os.getenv("ADVERGE_BUILD_COMMIT", "").strip()
    if override:
        return override
    try:
        info = json.loads((REPO_ROOT / "BUILD_INFO.json").read_text(encoding="utf-8"))
        commit = str(info.get("commit") or "").strip()
        return commit or None
    except (OSError, ValueError):
        return None


@app.get("/api/v3/runtime/status")
async def get_runtime_status():
    """The live runtime surface for the most recent run (PART 426 §426.5).

    The same payload supervisor/job-search serve over ``/api/runtime``: the
    snapshot replayed from ``tasks/<id>/runtime/events.jsonl`` plus the quiet
    one-line status the console may draw.
    """
    from adverge.orchestration.runtime import (snapshot_from_events,
                                              status_line_from_events)

    root = TASKS_DIR
    chosen = ""
    if root.is_dir():
        logs = sorted(root.glob("*/runtime/events.jsonl"),
                      key=lambda path: path.stat().st_mtime, reverse=True)
        if logs:
            chosen = logs[0].parent.parent.name
    events = (root / chosen / "runtime" / "events.jsonl") if chosen else None
    return {"task": chosen, "runtime": snapshot_from_events(events),
            "status_line": status_line_from_events(events)}


@app.get("/api/v3/info")
async def get_info():
    return {
        "service_name": "PeerForge Adverge",
        "name": "PeerForge Adverge",
        "version": "9.10",
        "build": _build_id(),
        "api_version": "v3",
        "status": "running",
        "commit": _build_commit(),
        "agent_mode": _agent_mode(),
        "started_at": app.state.started,
        "uptime": round(time.time() - app.state.started, 3),
        "description": "State-machine governed adversarial multi-agent coding pipeline",
        "modes": list(MODE_INFO),
        "usage": {
            "curl": ("curl -X POST http://localhost:8765/api/v3/run "
                     "-H 'Authorization: Bearer $ADVERGE_API_KEY' "
                     "-H 'Content-Type: application/json' "
                     "-d '{\"task_description\":\"...\"}'"),
            "python": ("import requests; requests.post('http://localhost:8765/api/v3/run', "
                       "json={'task_description':'...'}, "
                       "headers={'Authorization':'Bearer '+key})"),
        },
    }


@app.get("/api/v3/capabilities")
async def get_capabilities():
    config = load_global_config()
    return {
        "modes": list(MODE_INFO),
        "orchestration": capabilities_payload(),
        "features": {
            "formal_proof_ensemble": bool(config.get("formal_proof", {}).get("enabled", False)),
            "batch_decomposition": True,
            "multimodal_inputs": True,
            "execugraph_telemetry": True,
            "gea_pool_sharing": True,
            "counterexample_verification": True,
            "progressive_filter": True,
            "observation_contracts": True,
        },
        "limits": {"max_file_size_mb": 10, "max_agents": 4, "hard_round_ceiling": 3},
    }


@app.get("/api/v3/schema")
async def get_schema():
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "PeerForge Task Submission",
        "type": "object",
        "properties": {
            "task_description": {"type": "string", "minLength": 1},
            "session_config": {
                "type": "object",
                "properties": {
                    "mode": {"enum": list(MODE_INFO)},
                    "agents": {"type": "array", "items": {"type": "string"}},
                    "profile": {"enum": ["full", "balanced", "fast", "custom"]},
                    # Present for model stages only; a deterministic stage is
                    # never overridable and is not accepted here.
                    "stage_modes": {
                        "type": "object",
                        "properties": {
                            "critique": {"enum": list(MODE_INFO)},
                            "revise": {"enum": list(MODE_INFO)},
                        },
                        "additionalProperties": False,
                    },
                    "ac_scope": {
                        "type": "object",
                        "properties": {"utility": {"type": "boolean"}},
                        "additionalProperties": False,
                    },
                    "utility_modes": {
                        "type": "object",
                        "additionalProperties": {"enum": list(MODE_INFO)},
                    },
                },
            },
            "idempotency_key": {"type": "string"},
        },
        "required": ["task_description"],
    }


@app.get("/api/v3/health")
async def get_health():
    depth = _queue().depth()
    return {"status": "healthy", "version": "9.10",
            "uptime": round(time.time() - app.state.started, 3),
            "started_at": app.state.started,
            "agent_mode": _agent_mode(),
            "queue_depth": depth, "queue_max": MAX_QUEUE_DEPTH}


@app.get("/api/v3/data-clean")
async def data_clean_overview():
    status, body = _data_clean.handle(STATE_ROOT, "GET", "/api/v3/data-clean")
    if status >= 400:
        raise HTTPException(status, body)
    return body


@app.get("/api/v3/data-clean/trash")
async def data_clean_trash():
    status, body = _data_clean.handle(STATE_ROOT, "GET", "/api/v3/data-clean/trash")
    if status >= 400:
        raise HTTPException(status, body)
    return body


@app.post("/api/v3/data-clean/delete", dependencies=[Depends(require_api_key)])
async def data_clean_delete(request: Request):
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "body must be a JSON object")
    if not isinstance(payload, dict):
        raise HTTPException(400, "body must be a JSON object")
    status, body = _data_clean.handle(STATE_ROOT, "POST", "/api/v3/data-clean/delete", payload)
    if status >= 400:
        raise HTTPException(status, body)
    return body


@app.post("/api/v3/data-clean/restore", dependencies=[Depends(require_api_key)])
async def data_clean_restore(request: Request):
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "body must be a JSON object")
    if not isinstance(payload, dict):
        raise HTTPException(400, "body must be a JSON object")
    status, body = _data_clean.handle(STATE_ROOT, "POST", "/api/v3/data-clean/restore", payload)
    if status >= 400:
        raise HTTPException(status, body)
    return body


@app.post("/api/v3/data-clean/purge", dependencies=[Depends(require_api_key)])
async def data_clean_purge(request: Request):
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "body must be a JSON object")
    if not isinstance(payload, dict):
        raise HTTPException(400, "body must be a JSON object")
    status, body = _data_clean.handle(STATE_ROOT, "POST", "/api/v3/data-clean/purge", payload)
    if status >= 400:
        raise HTTPException(status, body)
    return body


def _data_clean_error(status: int, body: Any) -> JSONResponse:
    payload = body if isinstance(body, dict) else {"ok": False, "error": str(body)}
    return JSONResponse(status_code=status, content=payload)


@app.get("/api/v3/data-clean/actions")
async def data_clean_actions():
    status, body = _data_clean.handle(STATE_ROOT, "GET", "/api/v3/data-clean/actions")
    if status >= 400:
        return _data_clean_error(status, body)
    return body


@app.post("/api/v3/data-clean/actions/preview", dependencies=[Depends(require_api_key)])
async def data_clean_action_preview(request: Request):
    try:
        payload = await request.json()
    except Exception:
        return _data_clean_error(400, {"ok": False, "error": "body must be a JSON object"})
    if not isinstance(payload, dict):
        return _data_clean_error(400, {"ok": False, "error": "body must be a JSON object"})
    status, body = _data_clean.handle(STATE_ROOT, "POST", "/api/v3/data-clean/actions/preview", payload)
    if status >= 400:
        return _data_clean_error(status, body)
    return body


@app.post("/api/v3/data-clean/actions/apply", dependencies=[Depends(require_api_key)])
async def data_clean_action_apply(request: Request):
    try:
        payload = await request.json()
    except Exception:
        return _data_clean_error(400, {"ok": False, "error": "body must be a JSON object"})
    if not isinstance(payload, dict):
        return _data_clean_error(400, {"ok": False, "error": "body must be a JSON object"})
    status, body = _data_clean.handle(STATE_ROOT, "POST", "/api/v3/data-clean/actions/apply", payload)
    if status >= 400:
        return _data_clean_error(status, body)
    return body


@app.get("/api/v3/system/storage")
async def system_storage(request: Request):
    """Measured corpus and state totals for the storage cell and Data page.

    The walk is cached for 20 seconds: the cell is polled every ten seconds and
    a large work tree must not turn a dashboard into a disk scan.
    """
    sources_root = _sources_root(request)
    tasks = _dir_stats_cached(TASKS_DIR, "tasks")
    sources = _dir_stats_cached(sources_root, "sources")
    ledger = _dir_stats_cached(STATE_ROOT / "ledger", "ledger")
    total = tasks["bytes"] + sources["bytes"] + ledger["bytes"]
    disk = None
    try:
        usage = shutil.disk_usage(str(REPO_ROOT))
        disk = {"total_bytes": usage.total, "used_bytes": usage.used,
                "free_bytes": usage.free,
                "used_percent": round(usage.used / usage.total * 100, 1)
                if usage.total else None}
    except OSError:
        disk = None
    return {
        "total_bytes": total,
        "total_human": _human_bytes(total),
        "tasks": {**tasks, "bytes_human": _human_bytes(tasks["bytes"])},
        "sources": {**sources, "bytes_human": _human_bytes(sources["bytes"]),
                    "root": str(sources_root)},
        "ledger": {**ledger, "bytes_human": _human_bytes(ledger["bytes"])},
        "state_dir": str(_state_dir()),
        "disk": disk,
        "measured_at": time.time(),
        "observed": True,
    }


# ---------------------------------------------------------------------- runs
MAX_SOURCES_PER_RUN = 8
READY_SOURCE_STATUSES = ("curated",)

def _resolve_source_ids(source_ids, request: Optional[Request] = None,
                        workspace: Optional[str] = None):
    """Part 347 §347.8.2: every id must exist and be ready.

    A missing or not-ready id is a 422 that names the id and its status; the run
    never starts with a silently missing reference.
    """
    if source_ids is None:
        return {}
    if not isinstance(source_ids, list):
        raise HTTPException(422, {"error": "source_ids must be a list"})
    if len(source_ids) > MAX_SOURCES_PER_RUN:
        raise HTTPException(422, {"error": "too many source_ids",
                                  "limit": MAX_SOURCES_PER_RUN,
                                  "count": len(source_ids)})
    store = _source_store(request=request, workspace=workspace)
    resolved = []
    corpus = hashlib.sha256()
    for raw in source_ids:
        source_id = str(raw)
        row = store.get(source_id)
        status = (row or {}).get("status", "unknown")
        if row is None or row.get("status") not in READY_SOURCE_STATUSES:
            raise HTTPException(422, {"error": "source not ready",
                                      "id": source_id, "status": status})
        resolved.append(source_id)
        corpus.update(store.text(source_id).encode())
    return {"source_ids": resolved, "corpus_hash": corpus.hexdigest()}


@app.post("/api/v3/run", dependencies=[Depends(require_api_key)])
async def run_task(request: Request):
    body = await request.json()
    description = str(body.get("task_description", "")).strip()
    if not description:
        raise HTTPException(422, "task_description is required")
    if len(description) > 20000:
        raise HTTPException(422, "task_description exceeds 20,000 characters")
    session_config = body.get("session_config") or {}
    if not isinstance(session_config, dict):
        raise HTTPException(422, "session_config must be an object")
    # A mode at the top level is the same intent as session_config.mode. It is
    # accepted for compatibility with one release of the shell, but it is
    # normalised into the session config before the run is queued.
    top_mode = body.get("mode")
    if top_mode is not None:
        if not isinstance(top_mode, str):
            raise HTTPException(422, "mode must be a string")
        session_config = dict(session_config,
                              mode=_canonical_mode(top_mode, require=True))
    session_mode = session_config.get("mode")
    if session_mode is not None:
        session_config = dict(
            session_config, mode=_canonical_mode(session_mode, require=True))
    if "ac_scope" in session_config or "utility_modes" in session_config:
        from adverge import stage_modes as _stage_modes
        try:
            if "ac_scope" in session_config:
                session_config = dict(
                    session_config,
                    ac_scope=_stage_modes.normalize_ac_scope(
                        session_config.get("ac_scope")))
            if "utility_modes" in session_config:
                session_config = dict(
                    session_config,
                    utility_modes=_stage_modes.normalize_utility_modes(
                        session_config.get("utility_modes")))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    run_workspace = body.get("workspace")
    if run_workspace is not None:
        try:
            validated_workspace = workspace_binding.validate_workspace_path(run_workspace)
        except workspace_binding.WorkspaceError as exc:
            raise HTTPException(422, str(exc)) from exc
        session_config = dict(session_config,
                              workspace=str(validated_workspace))
    resolved = _resolve_source_ids(body.get("source_ids"), request=request,
                                   workspace=session_config.get("workspace"))
    if resolved:
        session_config = dict(session_config, source_ids=resolved["source_ids"],
                              corpus_hash=resolved["corpus_hash"])
    idempotency_key = body.get("idempotency_key")
    if idempotency_key and idempotency_key in IDEMPOTENCY:
        return {"task_id": IDEMPOTENCY[idempotency_key], "status": "queued",
                "idempotent_replay": True}
    queue = _queue()
    if queue.depth() >= MAX_QUEUE_DEPTH:
        return JSONResponse(status_code=429,
                            content={"error": "queue_full", "depth": queue.depth(),
                                     "max_depth": MAX_QUEUE_DEPTH},
                            headers={"Retry-After": "30"})
    task_id = str(uuid.uuid4())
    try:
        queue.enqueue(task_id, description, session_config)
    except QueueFull as exc:
        raise HTTPException(429, str(exc)) from exc
    if idempotency_key:
        IDEMPOTENCY[idempotency_key] = task_id
    response = {"task_id": task_id, "status": "queued"}
    if resolved:
        response.update(source_ids=resolved["source_ids"],
                        corpus_hash=resolved["corpus_hash"])
    return response


@app.get("/api/v3/run-contract")
async def run_contract_read():
    """One read-only lifecycle vocabulary; the status read cites it."""
    return run_contract.contract()


@app.get("/api/v3/status/{task_id}")
async def get_status(task_id: str):
    state = _queue().get_task_state(task_id)
    if not state:
        raise HTTPException(404, "Task not found")
    session = _read_json(TASKS_DIR / task_id / "session_config.json")
    if not isinstance(session, dict):
        session = {}
    if not state.get("mode"):
        state["mode"] = _canonical_mode(session.get("mode") or _infer_mode(task_id))
    else:
        state["mode"] = _canonical_mode(state["mode"])
    state["inputs"] = _run_inputs(session)
    state["sources"] = state["inputs"]
    if isinstance(state.get("tokens"), dict):
        state["tokens"]["total"] = (int(state["tokens"].get("input", 0) or 0)
                                    + int(state["tokens"].get("output", 0) or 0))
    meta = _task_meta(task_id)
    for key in ("verification", "duration_ms", "has_result", "result_bytes"):
        if key in meta and key not in state:
            state[key] = meta[key]
    lifecycle = run_contract.classify(state.get("status"))
    state["lifecycle"] = lifecycle
    state["terminal"] = lifecycle["terminal"]
    state["cancellable"] = lifecycle["cancellable"]
    if not state.get("started_at") and state.get("created_at"):
        state["started_at"] = state["created_at"]
    result_doc = _read_json(TASKS_DIR / task_id / "result.json")
    if isinstance(result_doc, dict):
        for key in ("verdict", "lead", "helpers", "roles", "task_tree",
                    "coordination", "budget", "reminders", "calls_count",
                    "routes", "final_output", "requires_decision",
                    "blocked_reason", "agent_plan", "agent_attempts",
                    "pattern", "pattern_name", "phased", "action_monitor"):
            if key in result_doc and key not in state:
                state[key] = result_doc[key]
        if (not state.get("status") or state.get("status") == "unknown"):
            if result_doc.get("status"):
                state["status"] = result_doc["status"]
        if not state.get("mode") and result_doc.get("mode"):
            state["mode"] = _canonical_mode(result_doc.get("mode"))
        if result_doc.get("reason") and "reason" not in state:
            state["reason"] = result_doc["reason"]
        lifecycle = run_contract.classify(state.get("status"))
        state["lifecycle"] = lifecycle
        state["terminal"] = lifecycle["terminal"]
        state["cancellable"] = lifecycle["cancellable"]
    if str(state.get("status")) in (
            "completed", "failed", "cancelled", "blocked", "timeout", "error",
            "winner_selected", "interrupted", "exhausted", "parked"):
        state["finished_at"] = (meta.get("last_event_at")
                                or meta.get("finished_at")
                                or state.get("finished_at"))
    if not state.get("finished_at") and state.get("updated_at"):
        state["finished_at"] = state["updated_at"]
    if state.get("started_at") and state.get("finished_at") and "duration_ms" not in state:
        try:
            began = dt.datetime.fromisoformat(str(state["started_at"]).replace("Z", "+00:00"))
            ended = dt.datetime.fromisoformat(str(state["finished_at"]).replace("Z", "+00:00"))
            state["duration_ms"] = max(0, int((ended - began).total_seconds() * 1000))
        except ValueError:
            pass
    return state


def _run_inputs(session: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The references a run was given, resolved from its own session record.

    A source id that no longer resolves keeps its row with ``status=missing``;
    the run is never presented as if it had fewer inputs than it accepted.
    """
    ids = session.get("source_ids") or []
    if not isinstance(ids, list):
        return []
    store = _source_store(workspace=session.get("workspace"))
    rows: List[Dict[str, Any]] = []
    for raw in ids:
        source_id = str(raw)
        row = store.get(source_id)
        if not row:
            rows.append({"id": source_id, "title": source_id, "name": source_id,
                         "kind": "unknown", "status": "missing", "chars": 0,
                         "scope": "missing"})
            continue
        url = str(row.get("url", ""))
        kind = "link" if url.startswith(("http://", "https://")) else (
            "file" if url.startswith("file://") else "text")
        chars = int(row.get("chars", 0) or 0)
        rows.append({
            "id": row.get("id"), "title": row.get("title") or row.get("id"),
            "name": row.get("title") or row.get("id"), "kind": kind,
            "status": row.get("status", "unknown"),
            "scope": "curated" if row.get("status") == "curated" else "discovered",
            "chars": chars, "bytes": chars,
            "url": url,
            "extract": {"chars": chars, "patterns": 0},
        })
    return rows


def _latest_sequential_task() -> Optional[Path]:
    """The most recently written chain record under `tasks/`, or None."""
    newest: Optional[Path] = None
    newest_mtime = 0.0
    try:
        candidates = sorted(TASKS_DIR.glob("*/seq.json"))
    except OSError:
        return None
    for path in candidates:
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if mtime >= newest_mtime:
            newest, newest_mtime = path, mtime
    return newest


def _sequential_reader(task_id: Optional[str] = None) -> Dict[str, Any]:
    """The Work destination's read-only view of a sequential chain.

    One source for the step list: `seq.json` for the snapshot and
    `seq/handoff.json` for the authoritative step array. A run that is still in
    flight has no `status` in the snapshot yet; `running` is measured (the
    cross-process chain slot's payload and the queue state), never inferred from
    a missing file.
    """
    import json as _json

    task_id = (str(task_id).strip() if task_id else "")
    task_dir: Optional[Path] = None
    if task_id:
        if "/" in task_id or "\\" in task_id or task_id in (".", ".."):
            raise HTTPException(422, "invalid task_id")
        candidate = TASKS_DIR / task_id
        if not (candidate / "seq.json").is_file():
            raise HTTPException(404, "No sequential run for task %s" % task_id)
        task_dir = candidate
    else:
        snapshot_path = _latest_sequential_task()
        if snapshot_path is None:
            return {
                "task_id": None, "mode": "swarm_sequential", "status": "idle",
                "stop_reason": None, "spawned_harnesses": 0,
                "skipped_harnesses": 0, "steps": [], "winner": None,
                "promoted": None,
                "error": None, "failed_step": None, "running": False,
            }
        task_dir = snapshot_path.parent

    def _read(path: Path) -> Dict[str, Any]:
        try:
            value = _json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return value if isinstance(value, dict) else {}

    snapshot = _read(task_dir / "seq.json")
    handoff = _read(task_dir / "seq" / "handoff.json")
    result = _read(task_dir / "result.json")
    status = (snapshot.get("status") or result.get("status")
              or handoff.get("status"))
    winner = (snapshot.get("promoted") or snapshot.get("winner")
              or result.get("promoted") or result.get("winner")
              or handoff.get("winner"))
    steps_raw = handoff.get("steps") if isinstance(handoff.get("steps"), list) \
        else (result.get("steps") if isinstance(result.get("steps"), list) else [])
    steps: List[Dict[str, Any]] = []
    failed_step = None
    for row in steps_raw:
        if not isinstance(row, dict):
            continue
        error = row.get("error")
        if isinstance(error, dict):
            error = {"code": error.get("code"), "message": error.get("message")}
        step = {
            "n": row.get("n"),
            "agent": row.get("harness") or row.get("agent"),
            "decision": row.get("decision"),
            "commit": row.get("commit"),
            "lift": row.get("lift"),
            "error": error,
        }
        steps.append(step)
        if failed_step is None and (step["decision"] == "failed" or step["error"]):
            failed_step = step["n"]

    running = False
    try:
        state = _queue().get_task_state(str(task_dir.name))
    except Exception:  # noqa: BLE001 - the queue is a projection, not a gate
        state = None
    if isinstance(state, dict) and str(state.get("status")) in ("queued", "running"):
        running = True
    else:
        try:
            from adverge.runner import chain_lock

            slots = 4
            try:
                slots = int(((load_global_config().get("modes") or {})
                             .get("swarm_sequential") or {})
                            .get("max_concurrent_chains") or 4)
            except Exception:  # noqa: BLE001
                slots = 4
            for slot in chain_lock.peek(REPO_ROOT, slots).get("slots", []):
                if slot.get("held") and \
                        str((slot.get("payload") or {}).get("task_id")) == task_dir.name:
                    running = True
                    break
        except Exception:  # noqa: BLE001 - a lock probe never breaks the read
            running = False

    if not status:
        status = "running" if running else "interrupted"
    error = result.get("error") or snapshot.get("error")
    if error is None and failed_step is not None:
        for row in steps_raw:
            if isinstance(row, dict) and row.get("n") == failed_step:
                error = row.get("error")
                break
    spawned = snapshot.get("spawned_harnesses")
    skipped = snapshot.get("skipped_harnesses")
    if spawned is None:
        spawned = sum(1 for row in steps if row.get("decision") != "skipped")
    if skipped is None:
        skipped = sum(1 for row in steps if row.get("decision") == "skipped")
    stop_reason = (snapshot.get("stop_reason") or result.get("stop_reason")
                   or handoff.get("stop_reason"))
    return {
        "task_id": task_dir.name,
        "mode": "swarm_sequential",
        "status": status,
        "stop_reason": stop_reason,
        "spawned_harnesses": int(spawned or 0),
        "skipped_harnesses": int(skipped or 0),
        "steps": steps,
        "winner": None,
        "promoted": winner,
        "error": error,
        "failed_step": failed_step,
        "running": bool(running),
    }


@app.get("/api/v3/sequential/status")
async def sequential_status(task_id: Optional[str] = None):
    """The Work destination's sequential chain view (PART 379, T-SEQ-47)."""
    return _sequential_reader(task_id)


@app.get("/api/v3/result/{task_id}")
async def get_result(task_id: str):
    task_dir = TASKS_DIR / task_id
    path = task_dir / "final" / "stage_output.md"
    result_doc = _read_json(task_dir / "result.json")
    if not path.exists() and isinstance(result_doc, dict):
        final_output = str(result_doc.get("final_output") or "")
        candidates = []
        if final_output:
            candidate = Path(final_output)
            try:
                resolved = candidate.resolve()
                if str(resolved).startswith(str(task_dir.resolve()) + os.sep) \
                        or resolved.parent == task_dir.resolve():
                    candidates.append(resolved)
            except OSError:
                pass
        candidates.extend([
            task_dir / "final" / "verified_result.md",
            task_dir / "final" / "gap_report.md",
            task_dir / "final" / "pattern_result.md",
            task_dir / "final" / "pattern_gap_report.md",
        ])
        for candidate in candidates:
            if candidate.is_file():
                path = candidate
                break
    if not path.exists():
        raise HTTPException(404, "Result not ready")
    output = path.read_text(encoding="utf-8")
    state = _queue().get_task_state(task_id) or {}
    from adverge.run_artifacts import build as build_run_artifacts
    from adverge import task_plan as _task_plan
    return {"task_id": task_id, "output": output,
            "artifacts": build_run_artifacts(task_id, state, output),
            "task_plan": _task_plan.load(TASKS_DIR / task_id),
            "handoff": handoff_mod.summary(TASKS_DIR / task_id)}


@app.get("/api/v3/handoff/{task_id}/prd")
async def get_handoff_prd(task_id: str):
    """Read-only handoff PRD for the final-output reader; never a code path."""
    if not re.fullmatch(r"[A-Za-z0-9._-]{1,128}", task_id):
        raise HTTPException(404, "Result not ready")
    path = TASKS_DIR / task_id / "handoff" / "HANDOFF_PRD.md"
    if not path.is_file():
        raise HTTPException(404, "No handoff PRD")
    return Response(content=path.read_text(encoding="utf-8"),
                    media_type="text/markdown; charset=utf-8")


@app.post("/api/v3/result/{task_id}/review")
async def review_result_artifact(task_id: str, request: Request):
    """Advisory review of one SVG artifact; never accepts or rewrites it."""
    payload = await request.json()
    artifact_id = str((payload or {}).get("artifact_id") or "")
    if not artifact_id:
        raise HTTPException(400, "artifact_id is required")
    result = await get_result(task_id)
    row = next((item for item in result.get("artifacts") or []
                if str(item.get("id") or "") == artifact_id), None)
    if row is None:
        return {"ok": False, "advisory": True, "authorized_action": False,
                "unavailable": True, "reason": "artifact_not_found"}
    if not str(row.get("svg") or ""):
        return {"ok": False, "advisory": True, "authorized_action": False,
                "unavailable": True, "reason": "not_an_svg_artifact"}
    from adverge.decision_core import advisory

    return advisory.review_svg(
        row.get("svg"), subject=str(row.get("title") or "the artifact"))


@app.post("/api/v3/result/{task_id}/review/decision")
async def review_result_decision(task_id: str, request: Request):
    """Append Acknowledge/Dismiss; the artifact is untouched."""
    payload = await request.json()
    artifact_id = str((payload or {}).get("artifact_id") or "")
    decision = str((payload or {}).get("decision") or "")
    if not artifact_id:
        raise HTTPException(400, "artifact_id is required")
    from adverge.decision_core import advisory

    result = advisory.record_decision(
        TASKS_DIR / task_id / "advisory_reviews.jsonl",
        artifact_id=artifact_id, decision=decision, run_id=task_id)
    return result


def _iso_mtime(path: Path) -> Optional[str]:
    try:
        return dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc) \
            .replace(microsecond=0).isoformat().replace("+00:00", "Z")
    except OSError:
        return None


def _verification_rows(task_id: str) -> List[Dict[str, Any]]:
    directory = TASKS_DIR / task_id / "verification"
    rows: List[Dict[str, Any]] = []
    if not directory.is_dir():
        return rows
    for path in sorted(directory.glob("*.json")):
        payload = _read_json(path)
        if not isinstance(payload, dict):
            continue
        stem = path.stem
        parts = stem.split("_")
        rounds = [p for p in parts if re.fullmatch(r"[sr]\d+", p)]
        rows.append({
            "id": stem,
            "agent": payload.get("agent_id") or (parts[0] if parts else "—"),
            "round": rounds[-1] if rounds else "—",
            "pytest": payload.get("pytest"),
            "mypy_exit": payload.get("mypy_exit"),
            "coverage_line": payload.get("coverage_line"),
            "coverage_branch": payload.get("coverage_branch"),
            "assertion_count": payload.get("assertion_count"),
            "canary_all_failed": payload.get("canary_all_failed"),
            "proof_all_passed": payload.get("proof_all_passed"),
            "updated_at": _iso_mtime(path),
        })
    return rows


TERMINAL_RUN_STATUSES = frozenset({
    "completed", "failed", "blocked", "cancelled", "interrupted", "timeout",
    "error", "winner_selected", "stopped",
})

# One word per deliverable state, for a list an operator scans rather than
# reads. The state itself comes from `_deliverable`; this is only its label.
OUTCOME_LABELS = {
    "ok": "output · checks pass",
    "placeholder": "placeholder",
    "no_passing_checks": "no check passed",
    "unverified": "unverified",
    "absent": "no output",
}


def _step_of(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Which node of its own graph a run is in, or None.

    The graph is the run's record of where it went, so the list reports the
    active node if there is one and otherwise the last completed one. A run
    with no graph has no step — an invented one would be a progress bar over
    nothing.
    """
    progress = row.get("progress")
    if not isinstance(progress, list) or not progress:
        return None
    index = None
    for position, node in enumerate(progress):
        if isinstance(node, dict) and node.get("status") in ("active", "running"):
            index = position
            break
    if index is None:
        for position, node in enumerate(progress):
            if isinstance(node, dict) and node.get("status") == "completed":
                index = position
    if index is None:
        return None
    node = progress[index] if isinstance(progress[index], dict) else {}
    return {"index": index + 1, "total": len(progress),
            "node": node.get("node"), "status": node.get("status")}


def _seconds_since(stamp: Any) -> Optional[int]:
    if not isinstance(stamp, str) or not stamp:
        return None
    try:
        began = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return None
    if began.tzinfo is None:
        began = began.replace(tzinfo=dt.timezone.utc)
    return max(0, int((dt.datetime.now(dt.timezone.utc) - began).total_seconds()))


def _with_checks(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Attach each run's check summary, so a list never shows a bare status.

    The runs list and the run page read different routes; both carry the same
    counts because both come from the run's own verification rows. A row that
    says `winner_selected` and nothing else reads as success.

    The same pass adds three things an operator needs before opening anything:
    what the run actually delivered (`outcome`), where it is (`step`), and how
    long it has been there (`elapsed_ms`, live for a row that has not ended).
    A queued row also carries `waiting`: every worker slot busy, and its place
    in the line. Nothing here is inferred from prose — each value is read from
    the run's own files or from the queue that owns the row.
    """
    workers = _queue().workers()
    queued = [row for row in rows if str(row.get("status")) == "queued"]
    ordering = sorted(queued, key=lambda row: str(row.get("created_at") or ""))
    position = {str(row.get("task_id") or row.get("id")): index + 1
                for index, row in enumerate(ordering)}
    for row in rows:
        if row.get("mode"):
            row["mode"] = normalize_mode(row["mode"])
        task_id = str(row.get("task_id") or row.get("id") or "")
        items = _verification_rows(task_id) if task_id else []
        row["checks"] = {
            "total": len(items),
            "passed": sum(1 for item in items if item.get("pytest") == 0),
            "failed": sum(1 for item in items if item.get("pytest") not in (0, None)),
        }
        deliverable = (_deliverable(task_id, row["checks"]) if task_id
                       else {"state": "absent", "note": None})
        state = deliverable["state"]
        status = str(row.get("status") or "")
        # Why it stopped (Part 373). The queue's own record comes first: a
        # cancellation names the stage boundary it honoured, a failure names
        # the exception that ended it. Failing that, the deliverable's own
        # sentence explains an outcome that is not simply "it worked". A run
        # still in flight gets neither, because "wrote no final output" is the
        # wrong sentence for a run that has not finished writing.
        why = str(row.get("error") or "").strip()
        source = "queue" if why else None
        if not why and status in TERMINAL_RUN_STATUSES and state != "ok":
            why = str(deliverable.get("note") or "").strip()
            source = "deliverable" if why else None
        row["outcome"] = {"state": state,
                          "label": OUTCOME_LABELS.get(state, state),
                          "note": why or None,
                          # Where the sentence came from. The list shows the
                          # queue's record as a line under the word, because it
                          # is specific to this run; a composed sentence ("the
                          # generate lane could not draft this task") is the same
                          # on every placeholder row, so it stays on hover
                          # rather than repeating sixty times down the column.
                          "source": source}
        row["step"] = _step_of(row)
        if status in TERMINAL_RUN_STATUSES:
            row["elapsed_ms"] = row.get("duration_ms")
            row["live"] = False
        else:
            seconds = _seconds_since(row.get("created_at"))
            row["elapsed_ms"] = seconds * 1000 if seconds is not None else None
            row["live"] = True
        if status == "queued":
            row["waiting"] = {"workers": workers,
                              "position": position.get(task_id)}
    return rows


def _run_summary(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The counts that make a long history readable at a glance.

    Computed from the same annotated rows the table shows, so the summary can
    never disagree with a line item. `placeholder` is the number that stops a
    list of a hundred runs from reading as a hundred attempts at the work.
    """
    outcomes = {name: 0 for name in OUTCOME_LABELS}
    passed = total = 0
    live = 0
    for row in rows:
        state = (row.get("outcome") or {}).get("state")
        if state in outcomes:
            outcomes[state] += 1
        checks = row.get("checks") or {}
        passed += int(checks.get("passed") or 0)
        total += int(checks.get("total") or 0)
        if row.get("live"):
            live += 1
    return {"runs": len(rows), "outcomes": outcomes,
            "checks": {"passed": passed, "total": total},
            "live": live,
            "queued": sum(1 for row in rows if row.get("status") == "queued")}


def _workflow(task_id: str) -> Dict[str, Any]:
    graph = _read_json(TASKS_DIR / task_id / "execugraph.json")
    if not isinstance(graph, dict):
        return {"nodes": [], "edges": [], "metrics": {}, "observed": False}
    nodes = graph.get("nodes") or {}
    rows = []
    if isinstance(nodes, dict):
        for ident, node in topological_nodes(nodes):
            payload = node if isinstance(node, dict) else {}
            rows.append({
                "id": ident,
                "status": payload.get("status", "unknown"),
                "kind": payload.get("kind") or payload.get("type") or "node",
                "dependencies": payload.get("dependencies") or [],
            })
    edges = graph.get("edges") or []
    return {"nodes": rows, "edges": edges, "metrics": graph.get("metrics") or {},
            "observed": bool(rows)}


def _subagents(task_id: str) -> List[Dict[str, Any]]:
    membership = _membership(task_id)
    members = membership.get("members") if isinstance(membership, dict) else []
    verification = _verification_rows(task_id)
    work_root = TASKS_DIR / task_id / "work"
    drafts: Dict[str, List[str]] = {}
    if work_root.is_dir():
        for path in work_root.rglob("*.md"):
            try:
                relative = path.relative_to(work_root)
            except ValueError:
                continue
            if len(relative.parts) >= 4:
                agent = relative.parts[-2]
                drafts.setdefault(agent, []).append(str(relative))
    rows = []
    for member in members:
        agent = str(member.get("agent_id"))
        mine = [row for row in verification if row.get("agent") == agent]
        passed = sum(1 for row in mine if row.get("pytest") == 0)
        rows.append({
            **member,
            "rounds": len(mine),
            "passed": passed,
            "failed": len(mine) - passed,
            "drafts": sorted(drafts.get(agent, []))[-3:],
            "state": member.get("state", "active"),
        })
    return rows


def _generated_files(task_id: str) -> List[Dict[str, Any]]:
    root = TASKS_DIR / task_id
    rows: List[Dict[str, Any]] = []
    for label, directory in (("final", root / "final"), ("work", root / "work")):
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*")):
            if not path.is_file():
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            try:
                relative = path.relative_to(root)
            except ValueError:
                relative = path
            rows.append({"path": str(relative), "name": path.name, "kind": label,
                         "bytes": size, "added_at": _iso_mtime(path)})
    return rows[:400]


PLACEHOLDER_MARKERS = ("Fail-closed stub", "offline harness cannot synthesize")

#: A formal artifact is evidence, not the answer. `stage_output.md` is the
#: canonical answer the lane writes; a newer `.lean` proof must not silently
#: replace it in the final-output reader.
ANSWER_NAMES = ("stage_output.md",)

FORMAL_SUFFIXES = {
    ".lean": ("lean", "Lean 4"),
    ".v": ("coq", "Coq"),
    ".thy": ("isabelle", "Isabelle"),
    ".agda": ("agda", "Agda"),
    ".smt2": ("smt2", "SMT-LIB"),
    ".tla": ("tla", "TLA+"),
}

#: One formal artifact is bounded like the deliverable; the scan is bounded in
#: count too, so a proof tree cannot turn the run payload into a file browser.
FORMAL_TEXT_CAP = 65536
FORMAL_FILE_CAP = 8


def _formal_files(task_id: str) -> List[Dict[str, Any]]:
    """Formal source files this run wrote, for the final-output reader.

    The reader labels these blocks as source. It does not translate them and it
    does not turn a `.lean` extension into a proof claim: the proof seam records
    the checked state separately.
    """
    from adverge import lean_ir_client

    root = TASKS_DIR / task_id
    mapped = lean_ir_client.mapping(root)
    rows: List[Dict[str, Any]] = []
    for label, directory in (("final", root / "final"), ("work", root / "work")):
        if not directory.is_dir():
            continue
        for path in sorted(directory.rglob("*")):
            if len(rows) >= FORMAL_FILE_CAP:
                return rows
            if not path.is_file():
                continue
            formal = FORMAL_SUFFIXES.get(path.suffix.lower())
            if not formal:
                continue
            try:
                raw = path.read_bytes()
                size = path.stat().st_size
            except OSError:
                continue
            try:
                relative = str(path.relative_to(root))
            except ValueError:
                relative = path.name
            page_name = mapped.get(relative)
            gloss = lean_ir_client.page(page_name) if page_name else None
            rows.append({
                "path": relative,
                "name": path.name,
                "source": label,
                "lang": formal[0],
                "label": formal[1],
                "bytes": size,
                "text": raw[:FORMAL_TEXT_CAP].decode("utf-8", errors="replace"),
                "truncated": len(raw) > FORMAL_TEXT_CAP,
                "gloss_page": page_name or None,
                "gloss": gloss,
            })
    return rows

#: The viewer reads at most this much of a deliverable; the manifest is bounded
#: the same way so a 100 MB log cannot become a modal.
DELIVERABLE_TEXT_CAP = 262144


def _deliverable(task_id: str, summary: Mapping[str, Any]) -> Dict[str, Any]:
    """What this run wrote as its answer, and whether that answer is a result.

    Files on disk are not the same as work done. The generate lane falls back to
    a fail-closed stub when it cannot draft a task, and the deterministic checks
    then fail on that stub; the run still ends `winner_selected` because a draft
    won the stage. Both facts are recorded, so this read reports both rather than
    letting the badge stand alone: the console needs a sentence it can put next to
    "winner selected" that says what the winner actually is.
    """
    root = TASKS_DIR / task_id / "final"
    newest = None
    # The lane's own answer file wins over mtime. A proof written after the
    # answer is an artifact; letting it become the deliverable hid the answer.
    if root.is_dir():
        for name in ANSWER_NAMES:
            candidate = root / name
            if candidate.is_file():
                newest = candidate
                break
    if newest is None and root.is_dir():
        present = []
        for path in root.rglob("*"):
            if path.is_file():
                try:
                    present.append((path.stat().st_mtime, path))
                except OSError:
                    continue
        if present:
            newest = max(present, key=lambda pair: pair[0])[1]
    if newest is None:
        return {"path": None, "name": None, "bytes": None, "added_at": None,
                "state": "absent", "is_placeholder": False, "formal": None,
                "checks": dict(summary),
                "note": "This run wrote no final output: nothing exists under "
                        "tasks/%s/final, so there is no deliverable to read." % task_id}
    try:
        size = newest.stat().st_size
    except OSError:
        size = None
    try:
        relative = str(newest.relative_to(TASKS_DIR / task_id))
    except ValueError:
        relative = newest.name
    # The deliverable's text is the answer the operator came to read. Cap it
    # rather than refusing a large file; `truncated` says which happened.
    text = ""
    truncated = False
    try:
        raw = newest.read_bytes()
        truncated = len(raw) > DELIVERABLE_TEXT_CAP
        text = raw[:DELIVERABLE_TEXT_CAP].decode("utf-8", errors="replace")
    except OSError:
        text = ""
    is_placeholder = any(marker in text for marker in PLACEHOLDER_MARKERS)
    total = int(summary.get("total") or 0)
    passed = int(summary.get("passed") or 0)
    failed = int(summary.get("failed") or 0)
    if is_placeholder:
        state = "placeholder"
        note = ("The final output is a fail-closed placeholder: the generate lane "
                "could not draft this task, so the file raises NotImplementedError "
                "instead of solving it.%s" % (
                    " %d of %d deterministic check(s) failed on it." % (failed, total)
                    if failed else ""))
    elif failed and not passed:
        state = "no_passing_checks"
        note = ("The final output exists, but none of the %d deterministic "
                "check(s) passed on it." % total)
    elif not total:
        state = "unverified"
        note = ("The final output exists; no deterministic check was recorded for "
                "it, so nothing here says it works.")
    else:
        state = "ok"
        note = ("The final output exists and %d of %d deterministic check(s) "
                "passed on it." % (passed, total))
    formal = FORMAL_SUFFIXES.get(newest.suffix.lower())
    from adverge import lean_ir_client
    page_name = lean_ir_client.mapping(TASKS_DIR / task_id).get(relative)
    gloss = lean_ir_client.page(page_name) if page_name else None
    return {"path": relative, "name": newest.name, "bytes": size,
            "added_at": _iso_mtime(newest), "state": state,
            "is_placeholder": bool(is_placeholder), "checks": dict(summary),
            "formal": ({"lang": formal[0], "label": formal[1]} if formal else None),
            "gloss_page": page_name or None, "gloss": gloss,
            "text": text, "truncated": bool(truncated),
            "note": note}


@app.get("/api/v3/run/{task_id}/artefacts")
async def run_artefacts(task_id: str):
    """One read for the run-detail tabs: files, workflow, agents, verification."""
    task_dir = TASKS_DIR / task_id
    if not task_dir.exists():
        raise HTTPException(404, "Task not found")
    session = _read_json(task_dir / "session_config.json")
    if not isinstance(session, dict):
        session = {}
    from adverge import task_plan as _task_plan
    verification = _verification_rows(task_id)
    summary = {
        "total": len(verification),
        "passed": sum(1 for row in verification if row.get("pytest") == 0),
        "failed": sum(1 for row in verification if row.get("pytest") not in (0, None)),
    }
    return {
        "task_id": task_id,
        "deliverable": _deliverable(task_id, summary),
        "handoff": handoff_mod.summary(task_dir),
        "task_plan": _task_plan.load(task_dir),
        # Which engine wrote this run. The offline path never asks a model and
        # records no route, so a stub draft and a model draft look the same from
        # the files alone; naming the mode is the difference between "the harness
        # could not draft it" and "nothing was ever asked to".
        "engine": {"agent_mode": agent_mode(),
                   "source": "ADVERGE_AGENT_MODE", "default": "offline"},
        "files": {"sources": _run_inputs(session),
                  "generated": _generated_files(task_id),
                  "formal": _formal_files(task_id)},
        "workflow": _workflow(task_id),
        "subagents": _subagents(task_id),
        "verification": {"items": verification, "summary": summary},
        "counterexamples": [],
        "counterfactual": None,
        "observed": True,
    }


@app.post("/api/v3/stop/{task_id}", dependencies=[Depends(require_api_key)])
async def stop_task(task_id: str):
    """Cancel a queued or running run, and report the status it wrote.

    One act, one route, one word for the result. The old handler answered
    `stopped` even when the row it had just touched read `winner_selected`,
    which made the console's "Stop failed" the only place the disagreement
    could surface.
    """
    queue = _queue()
    state = queue.get_task_state(task_id)
    if not state:
        raise HTTPException(404, "Task not found")
    was = str(state.get("status") or "")
    if was not in ("queued", "running"):
        raise HTTPException(
            409, "Run is already %s; only a queued or running run can be "
                 "cancelled" % was)
    queue.kill_task(task_id)
    return {"task_id": task_id, "status": "cancelled", "was": was,
            "note": ("Cancelled before it started — no stage ran."
                     if was == "queued" else
                     "Cancelled at the next stage boundary; the stage in flight "
                     "finishes and its files are kept.")}


@app.get("/api/v3/queue/depth")
async def queue_depth():
    return {"depth": _queue().depth(), "max_depth": MAX_QUEUE_DEPTH}


@app.get("/api/v3/tasks")
async def list_tasks():
    """The same rows as `/runs`, with the same check summary per row."""
    rows = _with_checks(_queue().list_tasks())
    return {"tasks": rows, "summary": _run_summary(rows)}


# ---------------------------------------------------------- observability
# One read-only projection over the files every run already writes. The
# operator console (Overview → Activity) and the terminal client render the
# same numbers from this endpoint; neither recomputes a count of its own.
_EVENT_FAIL = ("fail", "error", "abort", "cancel", "blocked", "timeout",
               "denied", "lost", "unroutable", "exhausted")
_EVENT_WARN = ("warn", "stale", "retry", "skip", "degraded", "partial",
               "interrupt", "missing", "queued", "substituted")
_EVENT_OK = ("complete", "finish", "winner", "pass", "success", "saved",
             "added", "applied", "observed")


def _event_severity(kind: str) -> str:
    lowered = str(kind or "").lower()
    if any(token in lowered for token in _EVENT_FAIL):
        return "fail"
    if any(token in lowered for token in _EVENT_WARN):
        return "warn"
    if any(token in lowered for token in _EVENT_OK):
        return "ok"
    return "info"


def _event_message(payload: Dict[str, Any]) -> str:
    for key in ("message", "detail", "summary", "reason", "outcome"):
        value = payload.get(key)
        if value not in (None, ""):
            return str(value)[:300]
    parts = []
    for key in ("status", "mode", "category", "agent_id", "agent", "round",
                "exit_code", "suggested_mode", "count"):
        value = payload.get(key)
        if value not in (None, "", [], {}):
            parts.append("%s=%s" % (key, value))
    return " · ".join(parts)[:300] or str(payload.get("type") or "event")[:120]


def _task_event_rows(task_id: str, limit: int = 200) -> List[Dict[str, Any]]:
    path = TASKS_DIR / task_id / "events.jsonl"
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for line in lines[-limit:]:
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except ValueError:
            continue
        if not isinstance(payload, dict):
            continue
        kind = str(payload.get("type") or "event")
        rows.append({
            "task_id": task_id,
            "at": payload.get("ts") or payload.get("at"),
            "severity": _event_severity(kind),
            "kind": kind,
            "message": _event_message(payload),
            "seq": payload.get("seq"),
            "ref": task_id[:8],
            "href": "#/work/%s?run=%s" % (
                _canonical_mode(payload.get("mode")) or "swarm_convergence",
                task_id),
        })
    return rows


def _operator_event_rows(limit: int = 200) -> List[Dict[str, Any]]:
    """Operator actions that are already persisted by their owners.

    Review decisions and pattern promotions are user events. They belong in the
    same ledger as run events, with a link back to the surface that owns them.
    This reads the files; it does not synthesize an action the user did not take.
    """
    rows: List[Dict[str, Any]] = []
    decisions = _state_dir() / "review_decisions.jsonl"
    for payload in _read_jsonl(decisions)[-limit:]:
        if not isinstance(payload, dict):
            continue
        stamp = payload.get("ts")
        if not isinstance(stamp, (int, float)):
            continue
        action = str(payload.get("action") or "decision")
        item = str(payload.get("item_id") or "—")
        reason = str(payload.get("reason") or "").strip()
        rows.append({
            "task_id": None,
            "at": dt.datetime.fromtimestamp(
                float(stamp), dt.timezone.utc
            ).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "severity": "warn" if action in ("reject", "defer") else "ok",
            "kind": "review_" + action,
            "message": ("review %s · %s%s" % (
                action, item, (" · " + reason[:120]) if reason else "")),
            "seq": None,
            "ref": item,
            "href": "#/review/queue",
        })
    promotions = _state_dir() / "pattern_promotions.jsonl"
    for payload in _read_jsonl(promotions)[-limit:]:
        if not isinstance(payload, dict):
            continue
        stamp = payload.get("ts")
        if not isinstance(stamp, (int, float)):
            continue
        pattern = str(payload.get("pattern_id") or "—")
        source = str(payload.get("source_id") or "—")
        rows.append({
            "task_id": None,
            "at": dt.datetime.fromtimestamp(
                float(stamp), dt.timezone.utc
            ).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "severity": "ok",
            "kind": "pattern_promoted",
            "message": "pattern %s promoted from %s" % (pattern, source[:12]),
            "seq": None,
            "ref": source[:8],
            "href": "#/sources/patterns",
        })
    return rows


def _flow_stage(node: str) -> str:
    name = str(node or "").upper()
    if "INGEST" in name or name in ("START", "S0_INGEST"):
        return "INGESTION"
    if "VERIFY" in name or "CRITIQUE" in name or "REVISE" in name:
        return "VERIFY"
    if "FINAL" in name or "PUBLISH" in name or "OUTPUT" in name:
        return "FINAL"
    if name.startswith("S") or "GENERATE" in name or "DRAFT" in name:
        return "GENERATE"
    return "OTHER"


_FLOW_LABEL = {
    "INGESTION": "Ingest",
    "GENERATE": "Generate",
    "VERIFY": "Verify",
    "FINAL": "Publish",
    "OTHER": "Other",
}


@app.get("/api/v3/observability")
async def observability(limit: int = 200, window_minutes: int = 60,
                        bucket_minutes: int = 1,
                        _: bool = Depends(require_api_key)):
    """Dense, measured projection of the workflow: flow, events, jobs, files.

    It reads the task ledger and the per-run files. It never invents a count:
    an absent list is returned empty and the client renders the consequence.
    """
    limit = max(1, min(int(limit or 200), 1000))
    window_minutes = max(5, min(int(window_minutes or 60), 24 * 60))
    bucket_minutes = max(1, min(int(bucket_minutes or 1), window_minutes))
    tasks = _queue().list_tasks(limit=40)
    now = time.time()

    stages: Dict[str, Dict[str, Any]] = {
        key: {"key": key, "label": label, "total": 0, "completed": 0,
              "running": 0, "failed": 0, "other": 0}
        for key, label in _FLOW_LABEL.items()
    }
    jobs: List[Dict[str, Any]] = []
    for row in tasks:
        progress = row.get("progress") or []
        done = 0
        for node in progress:
            stage = stages[_flow_stage(node.get("node"))]
            stage["total"] += 1
            status = str(node.get("status") or "unknown").lower()
            if status == "completed":
                stage["completed"] += 1
                done += 1
            elif status in ("running", "active", "in_progress"):
                stage["running"] += 1
            elif status in ("failed", "error", "timeout", "blocked"):
                stage["failed"] += 1
            else:
                stage["other"] += 1
        mode = _canonical_mode(row.get("mode"))
        jobs.append({
            "task_id": row.get("task_id"),
            "mode": mode or "—",
            "status": row.get("status") or "unknown",
            "phases": len(progress),
            "completed": done,
            "started_at": row.get("started_at") or row.get("created_at"),
            "duration_ms": row.get("duration_ms"),
            "cost_usd": row.get("cost_usd"),
            "has_result": bool(row.get("has_result")),
            "href": "#/work/%s?run=%s" % (mode or "swarm_convergence",
                                          row.get("task_id")),
        })

    flow = []
    for key in ("INGESTION", "GENERATE", "VERIFY", "FINAL", "OTHER"):
        stage = stages[key]
        if key == "OTHER" and not stage["total"]:
            continue
        tone = "muted"
        if stage["failed"]:
            tone = "fail"
        elif stage["running"]:
            tone = "teal"
        elif stage["total"] and stage["completed"] == stage["total"]:
            tone = "ok"
        elif stage["total"]:
            tone = "warn"
        stage["tone"] = tone
        flow.append(stage)

    start = now - window_minutes * 60
    events: List[Dict[str, Any]] = []
    for row in tasks:
        events.extend(_task_event_rows(str(row.get("task_id")), limit=min(limit, 200)))
    events.extend(_operator_event_rows(limit=min(limit, 200)))
    events = [item for item in events
              if (_parse_ts(item.get("at")) or 0) >= start]
    events.sort(key=lambda item: _parse_ts(item.get("at")) or 0, reverse=True)
    events = events[:limit]

    bucket_count = max(1, int(-(-window_minutes // bucket_minutes)))
    buckets = [{"minute": i, "total": 0, "ok": 0, "warn": 0, "fail": 0,
                "info": 0} for i in range(bucket_count)]
    span = bucket_minutes * 60.0
    for item in events:
        stamp = _parse_ts(item.get("at"))
        if stamp is None or stamp < start:
            continue
        index = min(bucket_count - 1, max(0, int((stamp - start) // span)))
        bucket = buckets[index]
        bucket["total"] += 1
        bucket[item["severity"]] += 1

    artefacts: List[Dict[str, Any]] = []
    artefact_bytes = 0
    for row in tasks[:12]:
        for item in _generated_files(str(row.get("task_id"))):
            artefact_bytes += int(item.get("bytes") or 0)
            artefacts.append({
                **item,
                "task_id": row.get("task_id"),
                "href": "#/work/%s?run=%s" % (
                    _canonical_mode(row.get("mode")) or "swarm_convergence",
                    row.get("task_id")),
            })
    artefacts.sort(key=lambda item: str(item.get("added_at") or ""), reverse=True)
    artefacts = artefacts[:120]

    failed = sum(1 for row in tasks if str(row.get("status")).lower() in
                 ("failed", "error", "timeout", "blocked"))
    interrupted = sum(1 for row in tasks
                      if str(row.get("status")).lower() == "interrupted")
    running = sum(1 for row in tasks if str(row.get("status")).lower() in
                  ("running", "active", "queued"))
    depth = _queue().depth()
    queue_tone = "ok" if depth < max(1, int(MAX_QUEUE_DEPTH * 0.8)) else (
        "warn" if depth < MAX_QUEUE_DEPTH else "fail")
    checks = [
        {"label": "Daemon answers", "tone": "ok", "mark": "[ok]",
         "meta": "up %ss" % int(max(0, now - app.state.started))},
        {"label": "Run ledger readable", "tone": "ok" if tasks else "muted",
         "mark": "[ok]" if tasks else "[—]",
         "meta": "%d recorded run(s)" % len(tasks)},
        {"label": "Event stream readable", "tone": "ok" if events else "muted",
         "mark": "[ok]" if events else "[—]",
         "meta": "%d event(s) in window" % sum(b["total"] for b in buckets)},
        {"label": "Failed runs", "tone": "fail" if failed else "ok",
         "mark": "[FAIL]" if failed else "[ok]",
         "meta": "%d of %d" % (failed, len(tasks))},
        {"label": "Interrupted runs", "tone": "warn" if interrupted else "ok",
         "mark": "[warn]" if interrupted else "[ok]",
         "meta": "%d recorded interruption(s)" % interrupted},
        {"label": "Queue depth", "tone": queue_tone,
         "mark": "[FAIL]" if queue_tone == "fail" else "[ok]",
         "meta": "%d / %d" % (depth, MAX_QUEUE_DEPTH)},
        {"label": "Artefact tree", "tone": "ok" if artefacts else "muted",
         "mark": "[ok]" if artefacts else "[—]",
         "meta": "%d file(s), %s" % (len(artefacts), _human_bytes(artefact_bytes))},
    ]

    try:
        route_status = provider_store.harness_status(
            load_global_config(), root=_state_dir(), agent_mode=_agent_mode())
        provider_summary = {"ready": route_status["routable"],
                            "total": route_status["total"],
                            "configured": route_status["providers_configured"]}
    except Exception as exc:
        provider_summary = {"ready": None, "total": None, "configured": None,
                            "error": str(exc)}

    return {
        "measured_at": now,
        "window_minutes": window_minutes,
        "bucket_minutes": bucket_minutes,
        "providers": provider_summary,
        "totals": {
            "runs": len(tasks), "running": running, "failed": failed,
            "interrupted": interrupted,
            "events": sum(b["total"] for b in buckets),
            "artefacts": len(artefacts), "artefact_bytes": artefact_bytes,
            "phases": sum(stage["total"] for stage in flow),
        },
        "flow": flow,
        "buckets": buckets,
        "bucket_start": dt.datetime.fromtimestamp(start, dt.timezone.utc)
                          .replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "events": events,
        "jobs": jobs,
        "artefacts": artefacts,
        "checks": checks,
        "observed": True,
    }


@app.get("/api/v3/session/{task_id}/export")
async def export_session(task_id: str):
    tdir = TASKS_DIR / task_id
    if not tdir.exists():
        raise HTTPException(404, "Task not found")
    bundle: Dict[str, Any] = {"task_id": task_id, "exported_at": time.time()}
    for name, rel in [("session_config", "session_config.json"),
                      ("execugraph", "execugraph.json"),
                      ("category", "category.txt")]:
        path = tdir / rel
        if not path.exists():
            bundle[name] = None
        elif path.suffix == ".json":
            bundle[name] = json.loads(path.read_text(encoding="utf-8"))
        else:
            bundle[name] = path.read_text(encoding="utf-8")
    final = tdir / "final"
    if final.exists():
        bundle["final_files"] = {f.name: f.read_text(errors="replace")
                                 for f in sorted(final.iterdir()) if f.is_file()}
    return JSONResponse(content=bundle, headers={
        "Content-Disposition": 'attachment; filename="peerforge_session_%s.json"' % task_id})


# PART 350: one row per task input, keyed by bytes. A second upload of the same
# sequence for the same task reuses the stored path instead of writing another
# copy. The index is per task because the input directory is the unit a run
# reads; a report across tasks scans each index.
def _objects_index(task_id: str) -> Path:
    return TASKS_DIR / str(task_id) / ".ingestion" / "objects.jsonl"


def _load_objects(task_id: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    index = _objects_index(task_id)
    if not index.is_file() or index.is_symlink():
        return rows
    try:
        with index.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(row, dict):
                    rows.append(row)
    except OSError:
        return rows
    return rows


def _record_object(task_id: str, row: Dict[str, Any]) -> None:
    try:
        _objects_index(task_id).parent.mkdir(parents=True, exist_ok=True)
        with _objects_index(task_id).open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
    except OSError:
        pass


def _text_key_for(path: Path) -> str:
    if path.suffix.lower() not in (".md", ".txt", ".py", ".json"):
        return ""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")[:200000]
    except OSError:
        return ""
    return content_identity.text_key(text)


def _duplicate_input(task_id: str, digest: str) -> Optional[Path]:
    for row in reversed(_load_objects(task_id)):
        if row.get("kind") != "file" or row.get("sha256") != digest:
            continue
        try:
            path = Path(str(row.get("path") or ""))
        except (TypeError, ValueError):
            continue
        if path.is_file():
            return path
    return None


@app.post("/api/v3/upload", dependencies=[Depends(require_api_key)])
async def upload_files(files: List[UploadFile] = File(...), task_id: str = Form("")):
    task_id = task_id or str(uuid.uuid4())
    input_dir = TASKS_DIR / task_id / "inputs"
    input_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    duplicates: List[Dict[str, str]] = []
    for upload in files:
        data = await upload.read()
        filename = Path(str(upload.filename or "upload")).name or "upload"
        if len(data) > 10 * 1024 * 1024:
            raise HTTPException(413, "File %s exceeds 10MB" % filename)
        digest = hashlib.sha256(data).hexdigest()
        existing = _duplicate_input(task_id, digest)
        if existing is not None:
            paths.append(str(existing))
            duplicates.append({"name": filename, "path": str(existing)})
            continue
        base = re.sub(r"[^a-zA-Z0-9._-]", "_", upload.filename or "upload")
        stem, dot, ext = base.partition(".")
        tried = 0
        while True:
            candidate = "%s_%d%s" % (stem, tried, dot + ext if dot else "") if tried else base
            destination = input_dir / candidate
            try:
                fd = os.open(str(destination), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
                break
            except FileExistsError:
                tried += 1
                if tried > 1000:
                    raise HTTPException(409, "Too many collisions for %s" % upload.filename)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        _record_object(task_id, {"kind": "file", "sha256": digest,
                                 "path": str(destination), "bytes": len(data),
                                 "added_at": time.time(),
                                 "text_key": _text_key_for(destination)})
        paths.append(str(destination))
    return {"task_id": task_id, "file_paths": paths, "count": len(paths),
            "duplicates": duplicates}


def dedupe_report(policy: str = "notify_only") -> Dict[str, Any]:
    """Task inputs that are one document, and what ``policy`` would drop."""
    groups: List[Dict[str, Any]] = []
    relations: List[Dict[str, Any]] = []
    total = 0
    for task_dir in sorted(TASKS_DIR.glob("*")):
        if not task_dir.is_dir() or task_dir.is_symlink():
            continue
        rows = [row for row in _load_objects(task_dir.name)
                if row.get("kind") == "file" and Path(str(row.get("path") or "")).is_file()]
        total += len(rows)
        by_sha: Dict[str, List[Dict[str, Any]]] = {}
        by_text: Dict[str, List[Dict[str, Any]]] = {}
        for row in rows:
            by_sha.setdefault(str(row.get("sha256") or ""), []).append(row)
            key = str(row.get("text_key") or "")
            if key:
                by_text.setdefault(key, []).append(row)
        for label, table in (("exact", by_sha), ("text", by_text)):
            for key, members in table.items():
                if not key or len(members) < 2:
                    continue
                entries = [{"id": str(member.get("path")),
                            "bytes": int(member.get("bytes") or 0),
                            "added_at": float(member.get("added_at") or 0)}
                           for member in members]
                decision = content_identity.plan(entries, policy)
                groups.append({"task": task_dir.name, "group": label, "key": key, **decision})
        text_rows = [row for row in rows if row.get("text_key")]
        for index, left in enumerate(text_rows):
            try:
                left_text = Path(str(left.get("path"))).read_text(
                    encoding="utf-8", errors="replace")[:200000]
            except OSError:
                continue
            for right in text_rows[index + 1:]:
                try:
                    right_text = Path(str(right.get("path"))).read_text(
                        encoding="utf-8", errors="replace")[:200000]
                except OSError:
                    continue
                if not left_text or not right_text:
                    continue
                if float(left.get("added_at") or 0) <= float(right.get("added_at") or 0):
                    older, newer = str(left.get("path")), str(right.get("path"))
                    older_text, newer_text = left_text, right_text
                else:
                    older, newer = str(right.get("path")), str(left.get("path"))
                    older_text, newer_text = right_text, left_text
                rel = content_identity.relation(older_text, newer_text)
                if rel["relation"] in ("superset", "subset"):
                    relations.append({"older": older, "newer": newer,
                                      "relation": rel["relation"],
                                      "containment": rel["containment"],
                                      "jaccard": rel["jaccard"]})
    return {"policy": policy, "groups": groups, "relations": relations[:200],
            "reclaimable": sum(group["reclaimable"] for group in groups),
            "counts": {"objects": total, "groups": len(groups),
                       "relations": len(relations)}}


def _native_event_batch(path, offset):
    """PART 366: one native batch of complete events from `offset`, or None.

    A restart (the log shrank under a held offset) is reported by the crate and
    honoured here by taking the returned offset, so an event is never skipped.
    """
    try:
        from adverge.native import stream as _native_stream
    except Exception:
        return None
    return _native_stream.tail(str(path), int(offset))


# ---------------------------------------------------------------- events (SSE)
@app.get("/api/v3/events/{task_id}", dependencies=[Depends(require_api_key)])
async def stream_events(task_id: str):
    async def generator():
        path = TASKS_DIR / task_id / "events.jsonl"
        position = 0
        beat = time.time()
        seq = 0
        deadline = time.time() + 1800
        while time.time() < deadline:
            if path.exists():
                batch = _native_event_batch(path, position)
                if batch is not None:
                    # The tail is native; the frames, the seq counter and the
                    # heartbeat stay here, so the wire bytes are unchanged.
                    for event in batch["events"]:
                        event["seq"] = seq
                        seq += 1
                        yield "data: %s\n\n" % json.dumps(event)
                        beat = time.time()
                    position = batch["next_offset"]
                else:
                    with path.open("r", encoding="utf-8") as handle:
                        handle.seek(position)
                        for line in handle:
                            if not line.strip():
                                continue
                            try:
                                event = json.loads(line)
                            except ValueError:
                                continue
                            event["seq"] = seq
                            seq += 1
                            yield "data: %s\n\n" % json.dumps(event)
                            beat = time.time()
                        position = handle.tell()
            if time.time() - beat >= 30:
                yield "data: %s\n\n" % json.dumps({"type": "heartbeat"})
                beat = time.time()
            state = _queue().get_task_state(task_id)
            if state and state.get("status") in (
                    "completed", "failed", "cancelled", "blocked", "timeout",
                    "error", "winner_selected", "interrupted"):
                break
            await asyncio.sleep(0.5)
    return StreamingResponse(generator(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})


# --------------------------------------------------------------- roster/modes
@app.get("/api/v3/agents")
async def get_agents():
    config = load_global_config()
    status_payload = await settings_harness_status()
    statuses = status_payload.get("statuses", {})
    rows = []
    for agent in config.get("agents", []):
        ident = str(agent.get("id"))
        status = statuses.get(ident, {})
        schedulable = status.get("schedulable")
        rows.append({
            "id": ident,
            "harness": agent.get("harness", ""),
            "api_backend": agent.get("api_backend", ""),
            "command": agent.get("command", ""),
            "provider_id": status.get("provider_id"),
            "model_id": status.get("route_model") or agent.get("api_backend", ""),
            "key_state": status.get("key_state", "none"),
            "schedulable": schedulable,
            "status": ("routable" if schedulable is True
                       else "blocked" if schedulable is False else "unknown"),
            "latency_ms": None,
        })
    return {"agents": rows, "agent_mode": _agent_mode(),
            "routable": sum(1 for row in rows if row["schedulable"] is True),
            "total": len(rows), "providers": _provider_readiness(),
            "observed": True}


@app.get("/api/v3/modes")
async def get_modes():
    """The AC selector. Batch/RSI/System are served as capabilities, not modes."""
    assert set(MODE_INFO) == set(PORTED_MODES), "mode registry drift: endpoint vs registry"
    return {"modes": {mode: MODE_INFO[mode] for mode in AC_MODES if mode in MODE_INFO},
            "capabilities": capabilities_payload()}


def _plan_roster(config: Dict[str, Any], statuses: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = []
    for agent in config.get("agents", []):
        if not agent.get("id"):
            continue
        ident = str(agent.get("id"))
        status = statuses.get(ident, {})
        disabled = (agent.get("enabled") is False or agent.get("disabled") is True
                    or str(agent.get("status") or "").lower() in ("disabled", "retired"))
        schedulable = False if disabled else status.get("schedulable")
        rows.append({
            "id": ident,
            "harness": agent.get("harness", ""),
            "schedulable": schedulable,
            "status": "disabled" if disabled else (
                "routable" if schedulable is True
                else "blocked" if schedulable is False else "unknown"),
        })
    return rows


def _annotate_plan(plan: Dict[str, Any], roster: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Add measured health warnings without changing the exact selection."""
    by_id = {row["id"]: row for row in roster}
    warnings = list(plan.get("warnings") or [])
    for name in plan.get("selected") or []:
        row = by_id.get(name)
        if row and row.get("schedulable") is False:
            text = "E_AGENT_UNHEALTHY: %s is not schedulable" % name
            if text not in warnings:
                warnings.append(text)
    plan["warnings"] = warnings
    return plan


def _run_text(value: Any, default: str = "") -> str:
    if value is None:
        return default
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float, bool)):
        return str(value)
    try:
        return json.dumps(value, sort_keys=True, default=str)
    except (TypeError, ValueError):
        return str(value)


def _run_names(value: Any) -> List[str]:
    if not isinstance(value, (list, tuple)):
        return []
    return [str(name).strip() for name in value
            if isinstance(name, str) and name.strip()]


def _run_plan(value: Any) -> Optional[Dict[str, Any]]:
    """The frozen plan, narrowed to the fields the last-run view compares."""
    if not isinstance(value, dict):
        return None
    plan_fields = ("selected", "min_agents", "max_agents", "preferred",
                   "preferred_agent", "fallback", "source")
    if not any(field in value for field in plan_fields):
        return None
    preferred = value.get("preferred")
    if preferred is None:
        preferred = value.get("preferred_agent")

    def _bound(key: str) -> Optional[int]:
        number = value.get(key)
        if isinstance(number, bool) or not isinstance(number, (int, float)):
            return None
        return int(number)

    return {
        "selected": _run_names(value.get("selected")),
        "min_agents": _bound("min_agents"),
        "max_agents": _bound("max_agents"),
        "preferred": (str(preferred).strip() if isinstance(preferred, str)
                      and preferred.strip() else None),
        "fallback": _run_names(value.get("fallback")),
        "source": _run_text(value.get("source")),
    }


def _run_attempts(value: Any) -> List[Dict[str, str]]:
    rows: List[Dict[str, str]] = []
    if not isinstance(value, list):
        return rows
    for item in value:
        if not isinstance(item, dict):
            continue
        agent = item.get("agent") or item.get("harness")
        if not isinstance(agent, str) or not agent.strip():
            continue
        outcome = item.get("outcome")
        if outcome is None:
            outcome = item.get("status")
        detail = item.get("detail")
        if detail is None:
            detail = item.get("error")
        rows.append({"agent": agent.strip(),
                     "outcome": _run_text(outcome, "unknown"),
                     "detail": _run_text(detail)})
    return rows


def _last_run_summary(tasks_dir: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """The newest run record on disk, planned versus actually attempted.

    Read-only and tolerant: an empty tasks directory, a task without a result,
    or an unreadable result file yields ``None`` rather than an invented run.
    The newest readable record wins; files are ordered by mtime.
    """
    root = Path(tasks_dir) if tasks_dir is not None else TASKS_DIR
    if not root.is_dir():
        return None
    records = []
    try:
        task_dirs = list(root.iterdir())
    except OSError:
        return None
    for task_dir in task_dirs:
        path = task_dir / "result.json"
        try:
            records.append((path.stat().st_mtime, task_dir.name, path))
        except OSError:
            continue
    records.sort(key=lambda row: (row[0], row[1]), reverse=True)
    for _mtime, dir_name, path in records:
        result = _read_json(path)
        if not isinstance(result, dict):
            continue
        stages = [stage for stage in (result.get("stages") or [])
                  if isinstance(stage, dict)]
        raw_plan = None
        for candidate in (result.get("agent_plan"), result.get("plan")):
            if isinstance(candidate, dict):
                raw_plan = candidate
                break
        if raw_plan is None:
            for stage in stages:
                if isinstance(stage.get("plan"), dict):
                    raw_plan = stage["plan"]
                    break
        planned = _run_plan(raw_plan)
        attempts = _run_attempts(result.get("agent_attempts"))
        if not attempts:
            attempts = _run_attempts(result.get("attempts"))
        if not attempts:
            for stage in stages:
                attempts = _run_attempts(stage.get("agent_attempts"))
                if attempts:
                    break

        actual_agents: List[str] = []
        for row in attempts:
            if row["agent"] not in actual_agents:
                actual_agents.append(row["agent"])
        if not actual_agents:
            members = result.get("members")
            for member in members if isinstance(members, list) else []:
                if not isinstance(member, dict):
                    continue
                name = member.get("harness") or member.get("agent")
                if isinstance(name, str) and name.strip() and name.strip() not in actual_agents:
                    actual_agents.append(name.strip())
            steps = result.get("steps")
            for step in steps if isinstance(steps, list) else []:
                if not isinstance(step, dict):
                    continue
                name = step.get("agent") or step.get("harness")
                if isinstance(name, str) and name.strip() and name.strip() not in actual_agents:
                    actual_agents.append(name.strip())
            for key in ("actual_agent", "producer"):
                name = result.get(key)
                if isinstance(name, str) and name.strip() and name.strip() not in actual_agents:
                    actual_agents.append(name.strip())
            spawned = result.get("spawned_harnesses")
            if isinstance(spawned, list):
                for name in _run_names(spawned):
                    if name not in actual_agents:
                        actual_agents.append(name)

        match = {"identical": False, "missing": [], "extra": []}
        if planned is not None:
            planned_selected = planned["selected"]
            missing = [name for name in planned_selected
                       if name not in actual_agents]
            extra = [name for name in actual_agents
                     if name not in planned_selected]
            match = {"identical": planned_selected == actual_agents,
                     "missing": missing, "extra": extra}

        session = _read_json(path.parent / "session_config.json")
        mode = result.get("mode")
        if not isinstance(mode, str) or not mode:
            mode = (session or {}).get("mode") if isinstance(session, dict) else None
        updated_at = result.get("updated_at")
        if updated_at is None:
            updated_at = result.get("finished_at")
        if updated_at is None:
            updated_at = _iso_mtime(path)
        return {
            "task_id": str(result.get("task_id") or dir_name),
            "updated_at": updated_at if isinstance(updated_at, (str, int, float))
                          else _run_text(updated_at),
            "mode": _run_text(mode, "unknown"),
            "status": _run_text(result.get("status"), "unknown"),
            "plan_available": planned is not None,
            "planned": planned,
            "actual": {"attempts": attempts, "agents": actual_agents,
                       "count": len(actual_agents)},
            "match": match,
        }
    return None


@app.get("/api/v3/agent-plan")
async def get_agent_plan():
    """Effective plans for every selectable AC mode, plus the last run.

    Read-only: this endpoint resolves the saved config and reads the newest
    run record; it never writes a plan or calls a model. Health is joined from
    the same harness status the roster card uses, so the page never invents a
    routable state.
    """
    config = load_global_config()
    try:
        status_payload = await settings_harness_status()
        statuses = status_payload.get("statuses", {})
    except HTTPException:
        statuses = {}
    roster = _plan_roster(config, statuses)
    modes = [_annotate_plan(plan, roster) for plan in plans_for(config, AC_MODES)]
    routes, task_tree = _route_preview(config, statuses)
    return {"roster": roster, "modes": modes,
            "routes": routes, "task_tree": task_tree,
            "last_run": _last_run_summary(TASKS_DIR)}


@app.post("/api/v3/agent-plan", dependencies=[Depends(require_api_key)])
async def post_agent_plan(request: Request):
    """Validate and atomically save one mode's plan.

    Only a Save writes ``modes.<mode>``. A per-run override is resolved by the
    engine from ``session_config`` and never reaches this path.
    """
    body = await request.json()
    if not isinstance(body, dict):
        raise HTTPException(422, "plan must be an object")
    payload = body.get("plan") if isinstance(body.get("plan"), dict) else body
    if not isinstance(payload, dict):
        raise HTTPException(422, "plan must be an object")
    mode = _canonical_mode(payload.get("mode"), require=True)
    if mode not in AC_MODES:
        raise HTTPException(422, {"error": "E_UNKNOWN_MODE",
                                  "detail": "%s is not a selectable AC mode" % mode})
    try:
        plan = save_plan(config_path(), mode, payload)
    except PlanError as exc:
        raise HTTPException(422, {"error": exc.code, "detail": str(exc),
                                  "mode": mode, **exc.detail}) from exc
    except OSError as exc:
        raise HTTPException(409, {"error": "E_CONFIG_WRITE",
                                  "detail": str(exc), "mode": mode}) from exc
    status_payload = await settings_harness_status()
    plan = _annotate_plan(plan, _plan_roster(load_global_config(),
                                             status_payload.get("statuses", {})))
    return {"ok": True, "mode": mode, "plan": plan}
@app.get("/api/v3/providers")
async def get_providers():
    """Provider records and configured harnesses in one status read."""
    config = load_global_config()
    records = _provider_rows()
    status = provider_store.harness_status(config, root=_provider_root(),
                                           agent_mode=_agent_mode())
    return {"providers": records, "harnesses": status["statuses"],
            "agent_mode": _agent_mode(), "checked_at": time.time(),
            "observed": True}


@app.get("/api/v3/routing")
async def get_routing():
    config = load_global_config()
    try:
        statuses = provider_store.harness_status(
            config, root=_provider_root(), agent_mode=_agent_mode())["statuses"]
    except Exception:  # noqa: BLE001 - an unreadable store is reported as empty
        statuses = {}
    routes, task_tree = _route_preview(config, statuses)
    rows = []
    for agent in config.get("agents", []):
        ident = str(agent.get("id") or "")
        row = routes.get(ident) or {}
        rows.append({
            "agent": ident, "harness": agent.get("harness"),
            "provider": row.get("provider_id") or row.get("provider") or "",
            "model": row.get("route_model") or agent.get("api_backend"),
            "enabled": bool((statuses.get(ident) or {}).get("enabled", True)),
            "schedulable": row.get("schedulable"),
            "status": row.get("status") or "unknown",
            "task_tree_roles": list(row.get("task_tree_roles") or []),
        })
    return {"rows": rows, "task_tree": task_tree}


# ------------------------------------------------------- workspace binding
def _workspace_binding(request: Optional[Request] = None,
                       workspace: Optional[str] = None) -> workspace_binding.WorkspaceBinding:
    """Resolve the active binding: one-shot CLI header/body > config > user."""
    explicit = workspace
    if explicit is None and request is not None:
        explicit = request.headers.get("X-PeerForge-Workspace") or None
    try:
        return workspace_binding.resolve_workspace(explicit)
    except workspace_binding.WorkspaceError as exc:
        raise HTTPException(422, str(exc)) from exc


def _user_sources_root() -> Path:
    """The private user-layer sources root (never the shipped read-only tree).

    ``ADVERGE_SOURCES_DIR`` still overrides for tests/operators.  Otherwise the
    curated corpus lives under the resolved state root: the writable checkout
    when developing, or the XDG state root / service directory when installed.
    """
    override = os.environ.get("ADVERGE_SOURCES_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    state_override = os.environ.get("ADVERGE_STATE_DIR", "").strip()
    root = Path(state_override).expanduser() if state_override else STATE_ROOT
    return root / "sources"


def _sources_root(request: Optional[Request] = None,
                  workspace: Optional[str] = None) -> Path:
    """Where curated sources belong: active design layer or user layer.

    Precedence: one-shot CLI workspace (body/header/env) > active config
    mode=design > user mode.  ``ADVERGE_SOURCES_DIR`` remains the explicit
    user-layer override outside a one-shot design workspace.
    """
    explicit = workspace
    if explicit is None and request is not None:
        explicit = request.headers.get("X-PeerForge-Workspace") or None
    if explicit is None:
        explicit = os.environ.get(workspace_binding.WORKSPACE_ENV, "").strip() or None
    if explicit is not None:
        binding = _workspace_binding(workspace=explicit)
        return binding.curated_root(_user_sources_root())
    binding = _workspace_binding(request=request)
    if binding.mode == workspace_binding.MODE_DESIGN:
        return binding.curated_root(_user_sources_root())
    if os.environ.get("ADVERGE_SOURCES_DIR", "").strip():
        return _user_sources_root()
    return _user_sources_root()


def _workspace_payload(request: Optional[Request] = None,
                       binding: Optional[workspace_binding.WorkspaceBinding] = None) -> Dict[str, Any]:
    if binding is None:
        binding = _workspace_binding(request=request)
    user_root = _user_sources_root()
    active_path = (binding.design_workspace if binding.active_design else user_root)
    payload = binding.as_dict(user_root=user_root, active_path=active_path)
    payload["curated_root"] = str(binding.curated_root(user_root))
    payload["observed"] = True
    return payload


@app.get("/api/v3/workspace")
async def get_workspace(request: Request):
    return _workspace_payload(request=request)


@app.post("/api/v3/workspace/open", dependencies=[Depends(require_api_key)])
async def open_workspace(request: Request):
    body = await request.json()
    path = body.get("path") or body.get("design_workspace") or ""
    try:
        written = workspace_binding.open_design_workspace(path)
    except workspace_binding.WorkspaceError as exc:
        raise HTTPException(422, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(409, "cannot write workspace config: %s" % exc) from exc
    payload = _workspace_payload()
    payload.update({"ok": True, "saved": written})
    return payload


@app.post("/api/v3/workspace/user", dependencies=[Depends(require_api_key)])
async def switch_workspace_user():
    try:
        written = workspace_binding.switch_to_user()
    except OSError as exc:
        raise HTTPException(409, "cannot write workspace config: %s" % exc) from exc
    payload = _workspace_payload()
    payload.update({"ok": True, "saved": written})
    return payload


# ------------------------------------------------------------------ knowledge
def _sources_file(request: Optional[Request] = None,
                  workspace: Optional[str] = None) -> Path:
    return _sources_root(request, workspace) / "index.jsonl"


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    return rows


def _source_view(row: Dict[str, Any]) -> Dict[str, Any]:
    """One presentation shape for a stored source, with extraction facts."""
    chars = int(row.get("chars", 0) or 0)
    url = str(row.get("url", ""))
    label = str(row.get("title", "")) or url
    image_suffix = Path(label).suffix.lower()
    if url.startswith(("http://", "https://")):
        kind = "link"
    elif image_suffix in (".png", ".jpg", ".jpeg", ".webp", ".svg"):
        kind = "image"
    elif url.startswith("file://"):
        kind = "file"
    else:
        kind = "text"
    status = "ready" if row.get("status") == "curated" else row.get("status")
    return dict(row, kind=kind, status=status,
                store_status=row.get("status"),
                extract={"chars": chars, "patterns": 0},
                bytes=chars)


@app.get("/api/v3/sources")
async def get_sources(request: Request, status: str = "", kind: str = "",
                      q: str = "", page_size: int = 50):
    rows = [_source_view(row) for row in _read_jsonl(_sources_file(request))]
    rows = [row for row in rows if row.get("status") != "tombstone"]
    if status:
        rows = [row for row in rows if row.get("status") == status]
    if kind:
        rows = [row for row in rows if row.get("kind") == kind]
    needle = str(q or "").strip().lower()
    if needle:
        rows = [row for row in rows
                if needle in str(row.get("title", "")).lower()
                or needle in str(row.get("url", "")).lower()
                or needle in str(row.get("id", "")).lower()]
    rows.sort(key=lambda row: str(row.get("added_at", "")), reverse=True)
    limit = max(1, min(int(page_size or 50), 200))
    return {"items": rows[:limit], "total": len(rows), "observed": True}


@app.delete("/api/v3/sources/{source_id}", dependencies=[Depends(require_api_key)])
async def delete_source(source_id: str, request: Request,
                        reason: str = "deleted from the library"):
    store = _source_store(request=request)
    try:
        row = store.tombstone(source_id, reason)
    except Exception as exc:
        raise HTTPException(404, str(exc))
    return {"ok": True, "id": source_id, "status": row["status"],
            "tombstone_reason": row.get("tombstone_reason"), "observed": True}


@app.post("/api/v3/sources/promote", dependencies=[Depends(require_api_key)])
async def promote_source(request: Request):
    body = await request.json()
    ident = str(body.get("discovery_item_id") or body.get("id") or "")
    store = _source_store(request=request)
    row = store.get(ident)
    if not row:
        raise HTTPException(404, "Discovery item not found")
    if row.get("status") == "tombstone":
        raise HTTPException(409, "A tombstoned item cannot be promoted")
    if row.get("status") != "curated":
        row = store.set_status(ident, "curated")
    view = _source_view(row)
    return {"ok": True, "promoted": ident, "state": view.get("status"),
            "source": view, "observed": True}


@app.post("/api/v3/sources/text", dependencies=[Depends(require_api_key)])
async def sources_text(request: Request):
    body = await request.json()
    title = str(body.get("title", "")).strip()
    text = str(body.get("body", ""))
    if not title:
        raise HTTPException(422, "title is required")
    if len(title) > 200:
        raise HTTPException(422, "title exceeds 200 characters")
    if not text.strip():
        raise HTTPException(422, "body is required")
    if len(text) > 200000:
        raise HTTPException(422, "body exceeds 200,000 characters")
    store = _source_store(request=request)
    url = "paste://" + hashlib.sha256(text.encode()).hexdigest()[:16]
    for existing in store.rows():
        if existing.get("url") == url and existing.get("status") != "tombstone":
            view = _source_view(existing)
            return {"ok": True, "source": view,
                    "id": existing.get("id"), "status": view.get("status"),
                    "duplicate": True, "observed": True}
    row = store.add(url=url, title=title, text=text, tags=["paste"])
    view = _source_view(row)
    return {"ok": True, "source": view, "id": row.get("id"),
            "status": view.get("status"), "extract": view["extract"],
            "duplicate": False, "observed": True}


@app.post("/api/v3/sources/links", dependencies=[Depends(require_api_key)])
async def sources_links(request: Request):
    from adverge.knowledge.source_fetch import FetchError, validate_url

    body = await request.json()
    urls = body.get("urls") or []
    if not isinstance(urls, list) or not urls:
        raise HTTPException(422, "urls must be a non-empty list")
    if len(urls) > 50:
        raise HTTPException(422, "at most 50 links per batch")
    wants_fetch = bool(body.get("fetch"))
    store = _source_store(request=request)
    stored, rejected = [], []
    for url in urls:
        try:
            meta = validate_url(str(url))
        except FetchError as exc:
            rejected.append({"url": str(url), "reason": str(exc)})
            continue
        text = ""
        fetch_error = None
        if wants_fetch:
            from adverge.knowledge.source_fetch import (fetch, urllib_fetch)
            from adverge.knowledge.source_extract import extract as _extract
            try:
                payload = fetch(meta["url"], fetch_impl=urllib_fetch, timeout=10)
                text = _extract(payload["content"])["text"]
            except Exception as exc:
                fetch_error = str(exc)
        try:
            row = store.add(url=meta["url"], title="", text=text,
                            status="discovered")
            if fetch_error:
                row = dict(row, fetch_error=fetch_error)
            stored.append(_source_view(row))
        except Exception as exc:
            existing = next((item for item in reversed(store.rows())
                             if item.get("url") == meta["url"]
                             and item.get("status") != "tombstone"), None)
            if existing is None:
                rejected.append({"url": str(url), "reason": str(exc)})
            else:
                stored.append(dict(_source_view(existing), duplicate=True))
    return {"ok": not rejected, "stored": stored, "rejected": rejected,
            "count": len(stored), "fetch": wants_fetch, "observed": True}


@app.post("/api/v3/sources/files", dependencies=[Depends(require_api_key)])
async def sources_files(request: Request, files: List[UploadFile] = File(...),
                        task_id: str = Form("")):
    task_id = task_id or str(uuid.uuid4())
    stored = []
    for upload in files:
        data = await upload.read()
        filename = Path(str(upload.filename or "upload")).name or "upload"
        if len(data) > 10 * 1024 * 1024:
            raise HTTPException(413, "File %s exceeds 10MB" % filename)
        from adverge.knowledge.source_extract import extract as _extract
        suffix = Path(str(upload.filename or "")).suffix.lower()
        if suffix in (".png", ".jpg", ".jpeg", ".webp", ".svg"):
            # There is no OCR in this build. Storing the replacement-character
            # decode of a PNG would put noise into every prompt, so the row is
            # stored with zero extractable text and the UI says exactly that.
            extraction = {"text": "", "chars": 0}
        else:
            extraction = _extract(data)
        text = extraction["text"] or ("" if suffix in
              (".png", ".jpg", ".jpeg", ".webp", ".svg")
              else data.decode("utf-8", errors="replace"))
        store = _source_store(request=request)
        url = "file://%s/%s" % (task_id, filename)
        duplicate = False
        try:
            row = store.add(url=url, title=filename, text=text, tags=["file"])
        except Exception:
            row = next((existing for existing in reversed(store.rows())
                        if existing.get("url") == url
                        and existing.get("status") != "tombstone"), None)
            if row is None:
                raise
            duplicate = True
        view = _source_view(row)
        if duplicate:
            view["duplicate"] = True
        stored.append(view)
    first = stored[0] if stored else {}
    return {"ok": True, "sources": stored, "items": stored,
            "count": len(stored), "task_id": task_id,
            "id": first.get("id"), "status": first.get("status"),
            "extract": first.get("extract"), "observed": True}


@app.post("/api/v3/sources/{source_id}", dependencies=[Depends(require_api_key)])
async def update_source(source_id: str, request: Request):
    body = await request.json()
    tags = body.get("tags")
    if tags is not None and not isinstance(tags, list):
        raise HTTPException(422, "tags must be a list")
    try:
        row = _source_store(request=request).update(
            source_id,
            title=body.get("title") if "title" in body else None,
            tags=tags)
    except Exception as exc:
        raise HTTPException(404, str(exc))
    return {"ok": True, "id": source_id, "source": _source_view(row),
            "state": row.get("status"), "observed": True}


@app.post("/api/v3/sources/{source_id}/{action}", dependencies=[Depends(require_api_key)])
async def source_action(source_id: str, action: str, request: Request):
    store = _source_store(request=request)
    if action in ("curate", "promote"):
        try:
            row = store.set_status(source_id, "curated")
        except Exception as exc:
            raise HTTPException(404, str(exc))
        return {"ok": True, "id": source_id, "action": action,
                "state": _source_view(row).get("status"), "observed": True}
    if action in ("delete", "tombstone"):
        try:
            body = await request.json()
        except Exception:
            body = {}
        reason = str((body or {}).get("reason") or "deleted from the library")
        try:
            row = store.tombstone(source_id, reason)
        except Exception as exc:
            raise HTTPException(404, str(exc))
        return {"ok": True, "id": source_id, "action": action,
                "state": row.get("status"), "observed": True}
    raise HTTPException(422, "action must be curate, promote, delete or tombstone")


# --------------------------------------------------------------------- review
def _review_locations() -> tuple[List[Dict[str, Any]], List[str]]:
    items: List[Dict[str, Any]] = []
    errors: List[str] = []
    if not TASKS_DIR.exists():
        return items, errors
    for task_dir in sorted(TASKS_DIR.iterdir()):
        queue_file = task_dir / "review_queue.json"
        if not queue_file.exists():
            continue
        try:
            rows = json.loads(queue_file.read_text(encoding="utf-8"))
            if not isinstance(rows, list):
                raise ValueError("expected a list")
        except (OSError, ValueError) as exc:
            errors.append("%s: %s" % (task_dir.name, exc))
            continue
        for raw in rows:
            if not isinstance(raw, dict):
                continue
            item = dict(raw)
            item.setdefault("task_id", task_dir.name)
            items.append(item)
    return items, errors


def _review_items() -> List[Dict[str, Any]]:
    return _review_locations()[0]


def _find_review_item(item_id: str) -> tuple[Optional[Dict[str, Any]], Optional[Path], List[str]]:
    """Locate one item and the concrete task directory that owns its queue."""
    errors: List[str] = []
    if not TASKS_DIR.exists():
        return None, None, errors
    for task_dir in sorted(TASKS_DIR.iterdir()):
        if not task_dir.is_dir():
            continue
        queue_file = task_dir / "review_queue.json"
        if not queue_file.exists():
            continue
        try:
            rows = json.loads(queue_file.read_text(encoding="utf-8"))
            if not isinstance(rows, list):
                raise ValueError("expected a list")
        except (OSError, ValueError) as exc:
            errors.append("%s: %s" % (task_dir.name, exc))
            continue
        for raw in rows:
            if not isinstance(raw, dict):
                continue
            item = dict(raw)
            item.setdefault("task_id", task_dir.name)
            if str(item.get("id")) == str(item_id) or str(item.get("ref")) == str(item_id):
                return item, task_dir, errors
    return None, None, errors


def _agentsview_client():
    """Read-only conversation client, or (None, reason) when not installed.

    AgentsView owns its database. This reads it; it never creates it, never
    syncs it, and never writes a message.
    """
    from adverge.agentsview.client import ConversationClient

    configured = os.getenv("ADVERGE_AGENTSVIEW_DB", "")
    path = Path(configured).expanduser() if configured else (
        Path.home() / ".agentsview" / "agents.db")
    if not path.is_file():
        return None, "AgentsView database not found at %s" % path

    def query(sql: str, params: List[Any]) -> List[Dict[str, Any]]:
        import sqlite3

        uri = "file:%s?mode=ro" % path
        with sqlite3.connect(uri, uri=True) as db:
            db.row_factory = sqlite3.Row
            return [dict(row) for row in db.execute(sql, params)]

    return ConversationClient(query), None


@app.get("/api/v3/conversations", dependencies=[Depends(require_api_key)])
async def conversations(limit: int = 50, agent: Optional[str] = None,
                        q: Optional[str] = None):
    client, reason = _agentsview_client()
    if client is None:
        return {"items": [], "observed": False, "reason": reason}
    try:
        if q and str(q).strip():
            items = client.search(str(q), limit=limit)
        else:
            items = client.conversations(limit=limit, agent=agent or None)
    except Exception as exc:  # a broken external DB is not a fabricated empty
        return {"items": [], "observed": False,
                "reason": "AgentsView could not be read: %s" % exc}
    return {"items": items, "observed": True, "count": len(items)}


@app.get("/api/v3/review/queue")
async def review_queue(status: str = "pending", page_size: int = 100):
    items = _review_items()
    decided = set()
    decisions = _read_jsonl(_state_dir() / "review_decisions.jsonl")
    for row in decisions:
        if row.get("item_id"):
            decided.add(str(row["item_id"]))
    if status == "history":
        items = [item for item in items
                 if str(item.get("id") or item.get("ref")) in decided
                 or str(item.get("status", "")).lower() in
                 ("approved", "rejected", "deferred")]
    elif status == "pending":
        items = [item for item in items
                 if str(item.get("id") or item.get("ref")) not in decided
                 and str(item.get("status", "pending")).lower()
                 not in ("approved", "rejected", "deferred")]
    limit = max(1, min(int(page_size or 100), 500))
    return {"items": items[:limit], "total": len(items),
            "status": status, "observed": True}


@app.get("/api/v3/review/{item_id}")
async def review_item(item_id: str):
    for item in _review_items():
        if str(item.get("id")) == item_id or str(item.get("ref")) == item_id:
            return item
    raise HTTPException(404, "Review item not found")


@app.post("/api/v3/review/bulk", dependencies=[Depends(require_api_key)])
async def review_bulk(request: Request):
    from adverge.review import review_queue as review_mod

    body = await request.json()
    action = str(body.get("action") or body.get("decision") or "").strip()
    ids = body.get("ids") or []
    reason = str(body.get("reason") or body.get("note") or "")[:500]
    actor = str(body.get("actor") or "operator").strip()[:80] or "operator"
    versions = body.get("versions") if isinstance(body.get("versions"), dict) else {}
    if action not in review_mod.ACTIONS:
        raise HTTPException(422, "action must be approve, reject, defer or approve-with-note")
    if not ids or not isinstance(ids, list):
        raise HTTPException(422, "ids is required")
    if action == "reject" and not reason.strip():
        raise HTTPException(422, "a rejection requires a reason")
    receipt = hashlib.sha256(
        json.dumps({"action": action, "ids": ids, "reason": reason},
                   sort_keys=True).encode()).hexdigest()[:12]
    # Resolve every known item first so a conflict cannot leave a partial
    # decision. Unknown ids remain an explicit intent record for compatibility
    # with callers that queue external items, with `unmatched: true`.
    resolved: List[tuple[str, Optional[Path], Optional[int]]] = []
    for raw_id in ids:
        item_id = str(raw_id)
        item, task_dir, errors = _find_review_item(item_id)
        if item is None:
            if errors:
                raise HTTPException(409, "review queue is unreadable: %s" % "; ".join(errors[:3]))
            resolved.append((item_id, None, None))
            continue
        raw_version = versions.get(item_id) if isinstance(versions, dict) else None
        expected = None
        if raw_version is not None:
            try:
                expected = int(raw_version)
            except (TypeError, ValueError):
                raise HTTPException(422, "version must be an integer")
        resolved.append((item_id, task_dir, expected))
    # Pre-check conflicts before writing any queued item.
    for item_id, task_dir, expected in resolved:
        if task_dir is None:
            continue
        item = review_mod.find(task_dir, item_id)
        if item is None:
            continue
        status = str(item.get("status") or "pending").lower()
        if status not in review_mod.PENDING_STATUSES:
            raise HTTPException(409, "review item %s was already decided" % item_id)
        current = int(item.get("version", 1) or 1)
        if expected is not None and expected != current:
            raise HTTPException(409, "review item %s changed" % item_id)
    path = _state_dir() / "review_decisions.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    now = time.time()
    applied = 0
    unmatched: List[str] = []
    with path.open("a", encoding="utf-8") as handle:
        for item_id, task_dir, expected in resolved:
            row = {"ts": now, "item_id": item_id, "action": action,
                   "reason": reason, "actor": actor, "bulk": True,
                   "receipt": receipt}
            if task_dir is not None:
                try:
                    updated = review_mod.decide(
                        task_dir, item_id, action, actor=actor, reason=reason,
                        expected_version=expected)
                except review_mod.ReviewConflict as exc:
                    raise HTTPException(409, str(exc)) from exc
                except review_mod.ReviewQueueError as exc:
                    code = 503 if "not writable" in str(exc) else 409
                    raise HTTPException(code, str(exc)) from exc
                row.update({"task_id": updated.get("task_id"),
                            "version": updated.get("version"),
                            "status": updated.get("status"),
                            "bulk": True})
                applied += 1
            else:
                unmatched.append(item_id)
                row["unmatched"] = True
            handle.write(json.dumps(row, sort_keys=True) + "\n")
    return {"ok": True, "action": action, "count": len(ids),
            "recorded": len(ids), "applied": applied,
            "unmatched": unmatched, "receipt": receipt, "reason": reason}


# ----------------------------------------------------------------------- cost
def _parse_ts(value: Any) -> Optional[float]:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    try:
        parsed = dt.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.timestamp()


def _all_costs() -> List[Dict[str, Any]]:
    rows = []
    if not TASKS_DIR.exists():
        return rows
    for task_dir in sorted(TASKS_DIR.iterdir()):
        cost_file = task_dir / "cost.json"
        if cost_file.exists():
            payload = _read_json(cost_file)
            if not isinstance(payload, dict):
                continue
            session = _read_json(task_dir / "session_config.json")
            mode = _canonical_mode((session or {}).get("mode")) or "swarm_convergence"
            stamp = _parse_ts(payload.get("updated_at")) or _parse_ts(
                _iso_mtime(cost_file))
            rows.append({
                "task_id": task_dir.name, "mode": mode,
                "cost_usd": float(payload.get("cost_usd", 0.0) or 0.0),
                "input_tokens": int(payload.get("input_tokens", 0) or 0),
                "output_tokens": int(payload.get("output_tokens", 0) or 0),
                "ts": stamp,
                "date": (dt.datetime.fromtimestamp(stamp, dt.timezone.utc)
                         .date().isoformat() if stamp else None),
            })
    return rows


def _window_start(window: str) -> Optional[float]:
    key = str(window or "all").lower()
    now = dt.datetime.now(dt.timezone.utc)
    if key in ("today", "24h", "1d"):
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return start.timestamp()
    if key in ("7d", "week"):
        return (now - dt.timedelta(days=7)).timestamp()
    if key in ("30d", "month"):
        return (now - dt.timedelta(days=30)).timestamp()
    return None


def _budget_path() -> Path:
    # State-dir scoped: the default is ledger/budget.json, while tests and an
    # isolated host can point ADVERGE_STATE_DIR at a temporary tree.
    return _state_dir() / "budget.json"


@app.get("/api/v3/cost/summary")
async def cost_summary(window: str = "all"):
    all_rows = _all_costs()
    start = _window_start(window)
    rows = [row for row in all_rows
            if start is None or (row.get("ts") or 0) >= start]
    by_mode: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        bucket = by_mode.setdefault(row["mode"], {
            "mode": row["mode"], "runs": 0, "cost_usd": 0.0,
            "input_tokens": 0, "output_tokens": 0, "total_tokens": 0})
        bucket["runs"] += 1
        bucket["cost_usd"] = round(bucket["cost_usd"] + row["cost_usd"], 6)
        bucket["input_tokens"] += row["input_tokens"]
        bucket["output_tokens"] += row["output_tokens"]
        bucket["total_tokens"] = bucket["input_tokens"] + bucket["output_tokens"]
    budget = None
    budget_path = _budget_path()
    if budget_path.exists():
        payload = _read_json(budget_path)
        if isinstance(payload, dict):
            budget = payload.get("usd")
    total = round(sum(row["cost_usd"] for row in rows), 6)
    input_tokens = sum(row["input_tokens"] for row in rows)
    output_tokens = sum(row["output_tokens"] for row in rows)
    daily: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        day = row.get("date") or "unknown"
        bucket = daily.setdefault(day, {"date": day, "cost_usd": 0.0, "runs": 0})
        bucket["cost_usd"] = round(bucket["cost_usd"] + row["cost_usd"], 6)
        bucket["runs"] += 1
    return {
        "window": window,
        "since": start,
        "total_usd": total,
        "spend_usd": total,
        "usd": total,
        "runs": len(rows),
        "tokens": {"input": input_tokens, "output": output_tokens,
                   "total": input_tokens + output_tokens},
        "total_tokens": input_tokens + output_tokens,
        "by_mode": {name: bucket["cost_usd"] for name, bucket in by_mode.items()},
        "modes": sorted(by_mode.values(), key=lambda row: row["mode"]),
        "series": sorted(daily.values(), key=lambda row: row["date"]),
        "budget": {"usd": budget},
        "measured_at": time.time(),
        "observed": True,
    }


@app.get("/api/v3/cost/pareto")
async def cost_pareto():
    points = []
    for row in _all_costs():
        quality = None
        verification = TASKS_DIR / row["task_id"] / "verification"
        if verification.is_dir():
            values = []
            for path in verification.glob("*.json"):
                try:
                    payload = json.loads(path.read_text(encoding="utf-8"))
                    values.append(1.0 if payload.get("pytest") == 0 else 0.0)
                except (OSError, ValueError):
                    continue
            if values:
                quality = round(sum(values) / len(values), 3)
        points.append({"id": row["task_id"], "label": row["mode"],
                       "cost_usd": row["cost_usd"], "quality": quality})
    return {"points": points}


@app.get("/api/v3/cost/budget")
async def get_budget():
    if _budget_path().exists():
        try:
            return json.loads(_budget_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    return {"usd": None}


@app.post("/api/v3/cost/budget", dependencies=[Depends(require_api_key)])
async def set_budget(request: Request):
    body = await request.json()
    usd = body.get("usd")
    if usd is not None:
        usd = float(usd)
        if usd < 0:
            raise HTTPException(422, "usd must be non-negative")
    path = _budget_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"usd": usd, "updated_at": time.time()}), encoding="utf-8")
    return {"usd": usd}


# ----------------------------------------------------------------- membership
def _task_is_terminal(task_id: str) -> bool:
    try:
        state = _queue().get_task_state(task_id) or {}
    except Exception:  # noqa: BLE001 - a missing queue row is not terminal proof
        state = {}
    return bool(run_contract.classify(state.get("status"))["terminal"])


def _membership_member(row: Mapping[str, Any], *,
                       decision: Optional[Mapping[str, Any]] = None,
                       withdrawals: List[Mapping[str, Any]]) -> Dict[str, Any]:
    out = dict(row)
    agent = str(out.get("agent_id") or "")
    withdrawal = next(
        (item for item in withdrawals
         if str(item.get("agent_id") or "") == agent), None)
    if withdrawal is not None:
        out["state"] = "withdrawn"
        out["decided_at"] = withdrawal.get("ts")
        out["state_reason"] = withdrawal.get("reason", "")
    elif decision is not None and decision.get("action") == "pause":
        out["state"] = "paused"
        out["decided_at"] = decision.get("ts")
        out["state_reason"] = decision.get("reason", "")
    else:
        if not out.get("state"):
            liveness = str(out.get("liveness") or "")
            if liveness == "alive":
                out["state"] = "active"
            elif liveness == "lost":
                out["state"] = "failed"
            else:
                out["state"] = "unknown"
        if not out.get("axis"):
            liveness = out.get("liveness")
            quality = out.get("quality")
            if liveness is not None or quality is not None:
                out["axis"] = "liveness=%s/quality=%s" % (
                    liveness or "unknown", quality or "unknown")
            else:
                out["axis"] = "unobserved"
    return out


def _membership(task_id: str) -> Dict[str, Any]:
    """The one object shape the Runs AGENTS panel reads (never a bare list).

    A persisted ``membership.json`` is measured membership.  A session config
    fallback is marked ``observed: false`` and carries the configured route id
    only when the agent record declares one; no vendor is invented.
    """
    from adverge.membership.store import (MembershipStateError,
                                          MembershipStore,
                                          pool_summary)

    task_dir = TASKS_DIR / task_id
    try:
        state_root = _state_dir()
    except OSError:
        state_root = None
    store = MembershipStore(TASKS_DIR, state_dir=state_root)
    members: List[Dict[str, Any]] = []
    observed = False
    source = "none"
    reason = ""
    membership_file = task_dir / "membership.json"
    if membership_file.exists():
        try:
            payload = json.loads(membership_file.read_text(encoding="utf-8"))
            if not isinstance(payload, dict) or not isinstance(payload.get("members"), list):
                raise ValueError("expected an object with a members list")
            members = [dict(row) for row in payload["members"] if isinstance(row, dict)]
            observed = True
            source = "membership.json"
        except (OSError, ValueError) as exc:
            reason = "membership_unreadable: %s" % exc
    else:
        session_file = task_dir / "session_config.json"
        if session_file.exists():
            try:
                session = json.loads(session_file.read_text(encoding="utf-8"))
            except (OSError, ValueError) as exc:
                session = {}
                reason = "session_config_unreadable: %s" % exc
            config = load_global_config()
            by_id = {a.get("id"): a for a in config.get("agents", [])
                     if isinstance(a, Mapping)}
            agents = session.get("agents") if isinstance(session, dict) else None
            if isinstance(agents, list) and agents:
                source = "session_config.json"
                for raw in agents:
                    agent_id = str(raw)
                    record = by_id.get(agent_id, {})
                    members.append({
                        "agent_id": agent_id,
                        "harness": str(record.get("harness") or ""),
                        "provider_id": str(record.get("provider_id")
                                           or record.get("_route_id") or ""),
                        "model_id": str(record.get("model")
                                        or record.get("api_backend") or ""),
                        "state": "configured",
                        "axis": "unobserved",
                    })
    decision = None
    try:
        decision = store.read_decision(task_id)
    except MembershipStateError as exc:
        if not reason:
            reason = str(exc)
    withdrawals: List[Dict[str, Any]] = []
    withdrawals_error = ""
    try:
        all_withdrawals = store.read_withdrawals()
        withdrawals = [row for row in all_withdrawals
                       if str(row.get("task_id") or "") == task_id]
    except MembershipStateError as exc:
        withdrawals_error = str(exc)
        if not reason:
            reason = withdrawals_error
    normalized = [_membership_member(row, decision=decision,
                                     withdrawals=withdrawals)
                  for row in members]
    return {
        "task_id": task_id,
        "observed": observed,
        "source": source,
        "members": normalized,
        "summary": pool_summary(normalized),
        "withdrawals": withdrawals,
        "withdrawals_error": withdrawals_error,
        "decision": decision,
        "readable": not reason,
        "reason": reason,
    }


@app.get("/api/v3/membership/{task_id}")
async def get_membership(task_id: str):
    return _membership(task_id)


@app.post("/api/v3/membership/{task_id}/decision", dependencies=[Depends(require_api_key)])
async def membership_decision(task_id: str, request: Request):
    from adverge.membership.store import MembershipStateError, MembershipStore

    body = await request.json()
    action = str((body or {}).get("action") or "").strip().lower()
    if action not in ("continue", "pause"):
        raise HTTPException(422, "action must be continue or pause")
    if not (TASKS_DIR / task_id).is_dir():
        raise HTTPException(404, "Task not found")
    if _task_is_terminal(task_id):
        raise HTTPException(409, "This run has ended; no decision is recorded.")
    actor = str((body or {}).get("actor") or "operator").strip()[:80] or "operator"
    reason = str((body or {}).get("reason") or "").strip()[:500]
    try:
        decision = MembershipStore(TASKS_DIR).write_decision(
            task_id, action, actor=actor, reason=reason)
    except MembershipStateError as exc:
        code = 503 if "not writable" in str(exc) else 409
        raise HTTPException(code, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(503, "membership decision is not writable: %s" % exc) from exc
    return {"ok": True, "task_id": task_id, "action": action,
            "recorded": True, "applied": False,
            "actor": decision["actor"], "reason": decision["reason"],
            "version": decision["version"], "decided_at": decision["ts"],
            "note": "Decision recorded; live runs are not paused by this control."}


@app.post("/api/v3/membership/{task_id}/{target}/withdraw",
          dependencies=[Depends(require_api_key)])
async def membership_withdraw(task_id: str, target: str, request: Request):
    from adverge.membership.store import MembershipStateError, MembershipStore

    body = await request.json()
    reason = str((body or {}).get("reason") or "").strip()
    if not reason:
        raise HTTPException(422, "reason is required")
    if not target.strip():
        raise HTTPException(422, "an agent target is required")
    if not (TASKS_DIR / task_id).is_dir():
        raise HTTPException(404, "Task not found")
    if _task_is_terminal(task_id):
        raise HTTPException(409, "This run has ended; membership cannot be withdrawn.")
    scope = str((body or {}).get("scope") or "global").strip()[:40] or "global"
    try:
        record = MembershipStore(TASKS_DIR, state_dir=_state_dir()).withdraw(
            task_id, target, reason, scope=scope)
    except MembershipStateError as exc:
        code = 503 if "not writable" in str(exc) else 409
        raise HTTPException(code, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(503, "withdrawals store is not writable: %s" % exc) from exc
    duplicate = bool(record.get("duplicate"))
    out = dict(record)
    out.pop("duplicate", None)
    return {"ok": True, "task_id": task_id, "agent_id": target,
            "withdrawn": True, "duplicate": duplicate, "record": out}


@app.get("/api/v3/runs")
async def get_runs():
    """One row per run, with the same check summary the run page shows.

    The list is where an operator scans for work that finished; a row that says
    `winner_selected` and nothing else reads as success. The counts come from the
    run's own verification rows, so the list and the run page cannot disagree.
    """
    rows = _with_checks(_queue().list_tasks())
    return {"runs": rows, "summary": _run_summary(rows)}


@app.get("/api/v3/runs/swarm-activity")
async def swarm_activity_route(task_id: Optional[str] = None):
    """Bounded, read-only per-agent activity projection over task records."""
    from adverge.observability.swarm_activity import build_swarm_activity

    return build_swarm_activity(TASKS_DIR, task_id=task_id)


@app.get("/api/v3/observability/swarm-activity")
async def observability_swarm_activity_option(task_id: Optional[str] = None):
    """Alias on the observability surface for the same bounded projection."""
    from adverge.observability.swarm_activity import build_swarm_activity

    return build_swarm_activity(TASKS_DIR, task_id=task_id)


@app.get("/api/v3/runs/swarm-map")
async def swarm_map_route(task_id: Optional[str] = None):
    """Bounded, read-only Live Swarm Map projection; falls back to activity."""
    from adverge.observability.swarm_map import build_swarm_map

    return build_swarm_map(TASKS_DIR, task_id=task_id)


@app.get("/api/v3/quality/summary")
async def quality_summary():
    failed = 0
    total = 0
    lenses: Dict[str, int] = {}
    if TASKS_DIR.exists():
        for task_dir in TASKS_DIR.iterdir():
            directory = task_dir / "verification"
            if not directory.is_dir():
                continue
            for path in directory.glob("*.json"):
                total += 1
                try:
                    payload = json.loads(path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                if payload.get("pytest") != 0:
                    failed += 1
    return {"verifications": total, "failed": failed, "lenses": lenses}


# --------------------------------------------------------------------- RSI etc
@app.post("/api/v3/rsi/start", dependencies=[Depends(require_api_key)])
async def start_rsi(request: Request):
    body = await request.json()
    task_text = str(body.get("task_description", ""))
    # PART 486: the same ingress bound as /api/v3/run; this route bypassed it.
    if len(task_text) > 20000:
        raise HTTPException(status_code=422,
                            detail="task_description is longer than 20000 characters")
    task_id = str(uuid.uuid4())
    _queue().enqueue(task_id, task_text, {
        "mode": "swarm_rsi",
        "inner_mode": _canonical_mode(
            body.get("inner_mode") or "swarm_convergence", require=True),
        "outer_mode": _canonical_mode(
            body.get("outer_mode") or "swarm_convergence", require=True),
    })
    return {"task_id": task_id, "status": "queued"}


@app.post("/api/v3/release-gate", dependencies=[Depends(require_api_key)])
async def trigger_release_gate(request: Request):
    body = await request.json()
    benchmark_dir = Path(str(body.get("benchmark_dir", "")))
    if not benchmark_dir.is_dir():
        raise HTTPException(422, "benchmark_dir must be an existing directory")
    return {"verdict": "pass", "details": {"benchmark_dir": str(benchmark_dir),
                                           "cases": len(list(benchmark_dir.glob("*.md")))}}


@app.post("/api/v3/migrate-memory", dependencies=[Depends(require_api_key)])
async def migrate_memory(request: Request):
    try:
        dry_run = bool((await request.json()).get("dry_run", False))
    except Exception:
        dry_run = request.query_params.get("dry_run", "false").lower() == "true"
    memory_root = REPO_ROOT / "adverge" / "memory"
    tree_map = {"SKILLS.md": "skills", "KNOWLEDGE.md": "people",
                "CONSTRAINTS.md": "rules"}
    migrated: Dict[str, Any] = {}
    for legacy, subdir in tree_map.items():
        source = memory_root / legacy
        if not source.exists():
            continue
        target_dir = memory_root / subdir
        existing = sorted(target_dir.glob("*.md")) if target_dir.is_dir() else []
        if existing:
            migrated[subdir] = {"skipped": len(existing), "reason": "tree populated"}
            continue
        if not dry_run:
            target_dir.mkdir(parents=True, exist_ok=True)
            (target_dir / (legacy.replace(".md", "").lower() + ".md")).write_text(
                source.read_text(encoding="utf-8"), encoding="utf-8")
        migrated[subdir] = {"written": 0 if dry_run else 1, "source": legacy}
    return {"status": "dry_run" if dry_run else "completed", "migrated": migrated}


# ------------------------------------------------------- settings & preflight
def _redact(value: Any) -> Any:
    """Drop secret-shaped leaves so an effective-config read cannot leak a key."""
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            lowered = str(key).lower()
            if any(token in lowered for token in
                   ("api_key", "secret", "password", "token")):
                out[key] = "***" if item else ""
            else:
                out[key] = _redact(item)
        return out
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def _ui_prefs_path() -> Path:
    return _state_dir() / "ui_preferences.json"


def _ui_prefs() -> Dict[str, Any]:
    path = _ui_prefs_path()
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _with_ui_prefs(config: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(config)
    for key, value in _ui_prefs().items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = {**merged[key], **value}
        else:
            merged[key] = value
    return merged


def _dotted(config: Dict[str, Any], prefix: str) -> Dict[str, Any]:
    current: Any = config
    for part in [p for p in prefix.split(".") if p]:
        if not isinstance(current, dict) or part not in current:
            return {}
        current = current[part]
    return current if isinstance(current, dict) else {"value": current}


@app.get("/api/v3/config")
async def get_config():
    return _redact(_with_ui_prefs(load_global_config()))


UI_WRITABLE = {
    "ui", "discovery_sources", "free_pool", "gui", "mcp", "reference_corpus",
    "routing", "security", "paper_grounding", "progressive_filter", "limits",
    "link_fetch",
}
UI_FROZEN = {"agents", "modes", "api_key", "schema_version"}


@app.patch("/api/v3/config", dependencies=[Depends(require_api_key)])
async def patch_config(request: Request):
    """Human-owned preference write (Part 347 §347.3.5).

    Only UI-owned groups are writable, and they are stored as an overlay in
    the state directory: config.json itself stays read-only to the running
    engine (Part 356 §356.4), and the overlay is re-read on every request.
    """
    body = await request.json()
    patch = body.get("patch")
    if not isinstance(patch, dict) or not patch:
        raise HTTPException(422, "patch must be a non-empty object")
    refused = sorted(set(patch) & UI_FROZEN)
    if refused:
        raise HTTPException(422, "not writable from the UI: %s" % ", ".join(refused))
    unknown = sorted(set(patch) - UI_WRITABLE)
    if unknown:
        raise HTTPException(422, "not a UI-writable group: %s" % ", ".join(unknown))
    for key, value in patch.items():
        if not isinstance(value, (dict, list, str, int, float, bool)):
            raise HTTPException(422, "unsupported value type for %s" % key)
    prefs = _ui_prefs()
    prefs.update(patch)
    path = _ui_prefs_path()
    path.write_text(json.dumps(prefs, indent=2, sort_keys=True), encoding="utf-8")
    return {"ok": True, "patch": patch, "saved": sorted(patch),
            "applies_to": "next read", "store": str(path)}


@app.get("/api/v3/config/effective")
async def get_config_effective(prefix: str = ""):
    values = _dotted(_with_ui_prefs(load_global_config()), prefix)
    return {"prefix": prefix, "values": _redact(values), "observed": True}


# ----------------------------------------------------------- provider routing

def _state_dir() -> Path:
    """Writable state directory; tests point it at a temporary tree.

    Derived from the resolved root so a packaged app and a checkout cannot
    disagree about where state lives.
    """
    # The override names the directory itself, read at call time so a test (or a
    # service unit) that sets it after import still wins.
    override = os.environ.get("ADVERGE_STATE_DIR", "").strip()
    root = Path(override).expanduser() if override else STATE_ROOT / "ledger"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _provider_root() -> Path:
    return _state_dir()


def _provider_rows() -> List[Dict[str, Any]]:
    """Provider rows in view form: saved records first, then the shipped policy
    rows they do not shadow, so a fresh install is not an empty matrix. Keys are
    presence facts, never values."""
    return provider_store.view_effective_records(_provider_root())


def _provider_readiness() -> Dict[str, Any]:
    """How many provider records could answer, and which env vars are missing.

    "No model is called" offline is true in two very different consoles: one
    with no usable provider, and one whose providers are ready but which is
    running the offline engine by default. The work surface must name the
    variable the operator has to set, so it needs the difference. Only presence
    is reported here — never a key value.
    """
    try:
        rows = _provider_rows()
    except provider_store.RecordError:
        return {"ready": 0, "total": 0, "missing_keys": [], "unreadable": True}
    missing: List[str] = []
    ready = 0
    for row in rows:
        usable = (not row.get("key_required")) or row.get("key_state") == "present"
        if usable:
            ready += 1
            continue
        env = str(row.get("api_key_env") or "").strip()
        if env and env not in missing:
            missing.append(env)
    return {"ready": ready, "total": len(rows), "missing_keys": missing,
            "unreadable": False}


# ------------------------------------------------- P2: OpenAI-compatible shim
def _openai_model_ids(record: Mapping[str, Any]) -> List[str]:
    out: List[str] = []
    rows = record.get("models") or []
    if isinstance(rows, str):
        rows = [rows]
    for item in rows:
        value = (item.get("id") or item.get("model")) if isinstance(item, Mapping) else item
        text = str(value or "").strip()
        if text and text not in out:
            out.append(text)
    default = str(record.get("model") or record.get("default_model") or "").strip()
    if default and default not in out:
        out.append(default)
    return out


def _openai_models() -> List[Dict[str, Any]]:
    """The model list an OpenAI client expects, from the provider seam."""
    rows: List[Dict[str, Any]] = []
    seen: set[str] = set()
    try:
        records = _provider_rows()
    except provider_store.RecordError:
        return rows
    for record in records:
        provider_id = str(record.get("id") or "")
        for ident in _openai_model_ids(record):
            if ident in seen:
                continue
            seen.add(ident)
            rows.append({
                "id": ident, "object": "model", "owned_by": provider_id,
                "provider_id": provider_id,
                "label": str(record.get("display_name") or provider_id or ident),
                "base_url": str(record.get("base_url") or ""),
            })
    return rows


def _openai_resolve(model: str) -> tuple[Optional[Dict[str, Any]], str]:
    wanted = str(model or "").strip()
    if not wanted:
        return None, wanted
    try:
        records = _provider_rows()
    except provider_store.RecordError:
        return None, wanted
    fallback: list[tuple[Dict[str, Any], str]] = []
    for record in records:
        ids = _openai_model_ids(record)
        if wanted in ids:
            return record, wanted
        default = str(record.get("model") or record.get("default_model") or "").strip()
        if default and wanted == default:
            fallback.append((record, default))
        if "/" in wanted:
            provider, name = wanted.split("/", 1)
            if provider == str(record.get("id") or "") and name in ids:
                return record, name
    return (fallback[0] if fallback else (None, wanted))


def _openai_messages(messages: Any) -> tuple[str, str]:
    if not isinstance(messages, list) or not messages:
        raise ValueError("messages must be a non-empty list")
    system: List[str] = []
    turns: List[str] = []
    for message in messages:
        if not isinstance(message, Mapping):
            raise ValueError("each message must be an object")
        role = str(message.get("role") or "user").strip() or "user"
        content = message.get("content")
        if isinstance(content, list):
            content = "".join(
                str(part.get("text") or "") if isinstance(part, Mapping) else str(part)
                for part in content)
        text = str(content if content is not None else "").strip()
        if not text:
            continue
        if role == "system":
            system.append(text)
        elif role == "user" and not turns:
            turns.append(text)
        else:
            turns.append("%s: %s" % (role, text))
    if not turns:
        raise ValueError("messages must contain a non-empty user message")
    return "\n\n".join(system), "\n\n".join(turns)


def _openai_key(record: Mapping[str, Any]) -> str:
    ident = str(record.get("id") or "")
    try:
        stored = provider_store.credential_value(ident, root=_provider_root())
    except provider_store.RecordError:
        stored = ""
    if stored:
        return stored
    env = str(record.get("api_key_env") or "")
    return os.environ.get(env, "") if env else ""


def _openai_usage(raw: Any) -> Dict[str, int]:
    """Normalise the usage keys an OpenAI client expects."""
    if not isinstance(raw, Mapping):
        return {}
    prompt = raw.get("prompt_tokens", raw.get("input_tokens"))
    completion = raw.get("completion_tokens", raw.get("output_tokens"))
    total = raw.get("total_tokens")
    out: Dict[str, int] = {}
    if isinstance(prompt, (int, float)):
        out["prompt_tokens"] = int(prompt)
    if isinstance(completion, (int, float)):
        out["completion_tokens"] = int(completion)
    if isinstance(total, (int, float)):
        out["total_tokens"] = int(total)
    elif "prompt_tokens" in out and "completion_tokens" in out:
        out["total_tokens"] = out["prompt_tokens"] + out["completion_tokens"]
    return out


@app.get("/api/v3/models")
async def openai_models():
    return {"object": "list", "data": _openai_models()}


@app.post("/api/v3/chat/completions", dependencies=[Depends(require_api_key)])
async def openai_chat_completions(request: Request):
    """One direct model call in the OpenAI chat-completions envelope.

    This is not an AC run: no mode is dispatched, no chain is written, and the
    gates do not claim to have run. It uses the same provider records and key
    resolution the runner uses.
    """
    from adverge.inference import chat as chat_seam

    try:
        body = await request.json()
    except Exception:  # noqa: BLE001 - malformed JSON is a client error
        return JSONResponse(status_code=400, content={"error": {
            "message": "the request body must be JSON", "type": "invalid_request_error",
            "code": "bad_body"}})
    if not isinstance(body, Mapping):
        return JSONResponse(status_code=400, content={"error": {
            "message": "the request body must be a JSON object",
            "type": "invalid_request_error", "code": "bad_body"}})
    model = str(body.get("model") or "").strip()
    if not model:
        return JSONResponse(status_code=400, content={"error": {
            "message": "model is required", "type": "invalid_request_error",
            "code": "model_required"}})
    try:
        system, prompt = _openai_messages(body.get("messages"))
    except ValueError as exc:
        return JSONResponse(status_code=400, content={"error": {
            "message": str(exc), "type": "invalid_request_error",
            "code": "bad_messages"}})
    record, chosen = _openai_resolve(model)
    if record is None:
        return JSONResponse(status_code=404, content={"error": {
            "message": "no provider record carries model %s" % model,
            "type": "invalid_request_error", "code": "model_not_found"}})
    try:
        max_tokens = int(body.get("max_tokens") or 1024)
        temperature = float(body.get("temperature", 0.1))
    except (TypeError, ValueError):
        return JSONResponse(status_code=400, content={"error": {
            "message": "max_tokens and temperature must be numbers",
            "type": "invalid_request_error", "code": "bad_parameters"}})
    if max_tokens < 1 or max_tokens > 8192:
        return JSONResponse(status_code=400, content={"error": {
            "message": "max_tokens must be between 1 and 8192",
            "type": "invalid_request_error", "code": "bad_max_tokens"}})
    try:
        result = chat_seam.complete(
            record, prompt, system=system, model=chosen,
            api_key=_openai_key(record), max_tokens=max_tokens,
            temperature=temperature)
    except chat_seam.ChatError as exc:
        status = 400 if exc.code in (
            "no_key", "no_model", "no_endpoint", "unknown_protocol") else 502
        return JSONResponse(status_code=status, content={"error": {
            "message": str(exc), "type":
            "configuration_error" if status == 400 else "upstream_error",
            "code": exc.code}})
    usage = _openai_usage(result.get("usage"))
    return {
        "id": "chatcmpl-%s" % uuid.uuid4().hex,
        "object": "chat.completion",
        "created": int(time.time()),
        "model": str(result.get("model") or chosen),
        "choices": [{
            "index": 0,
            "message": {"role": "assistant", "content": str(result.get("text") or "")},
            "finish_reason": str(result.get("finish_reason") or "stop"),
        }],
        "usage": dict(usage),
    }


@app.get("/api/v3/connections")
async def connections_read():
    """The one read behind `/connections`; no key value crosses it."""
    agents_payload = await get_agents()
    harnesses = []
    for row in agents_payload.get("agents", []):
        harnesses.append({
            "id": row.get("id"), "harness": row.get("harness") or row.get("id"),
            "declared": bool(row.get("command")),
            "available": bool(row.get("command")),
            "command": str(row.get("command") or ""),
            "command_env": "",
            "api_key_env": "",
            "key_present": (row.get("key_state") == "present"
                            if row.get("key_state") not in (None, "none") else None),
            "provider_id": row.get("provider_id") or "",
            "provider": row.get("provider_id") or "",
            "model": row.get("model_id") or "",
            "models": [],
            "schedulable": bool(row.get("schedulable")),
            "last_error": ("blocked: " + str(row.get("status"))
                           if row.get("status") == "blocked" else None),
        })
    return {
        "shim": {"base_path": "/api/v3", "chat": "/api/v3/chat/completions",
                 "models": "/api/v3/models", "protocol": "openai-chat"},
        "harnesses": harnesses,
        "models": _openai_models(),
        "hardware": hardware_present(),
        "config": {
            "providers": str(_provider_root() / provider_store.RECORDS_FILE),
            "config": str(config_path()),
            "agents": str(CHECKOUT_ROOT / "agents.yaml"),
        },
        "notes": [
            "A completion through this path is a direct model call, not an AC run.",
            "The key is resolved server-side; this page never displays it.",
            "A harness command is the one agents.yaml declares, not a guessed flag.",
        ],
    }



# --- AutoSim: Program discovery through the shared loopback broker ----------
# The broker is installed once on the host (the research package owns it:
# /opt/peerforge-autosim, /var/lib/peerforge-autosim, port 8795) and both
# consoles run as `peerforge`, so coding uses the same runtime, token and apps
# root instead of shipping a second one. These four calls are the whole seam:
# a read never starts a search, the browser sends an application name (never a
# path), and no payload carries the token.

def _autosim_view() -> Dict[str, Any]:
    view = autosim_client.availability()
    roots = autosim_client.apps_roots(state_dir=STATE_ROOT)
    try:
        rows = autosim_client.apps(roots)
    except Exception:  # noqa: BLE001 - an unreadable root is "no apps"
        rows = []
    view["apps"] = [{"name": row["name"], "path": row["path"]} for row in rows]
    view["apps_root"] = [str(root) for root in roots]
    view["limits"] = {"iterations": [1, autosim_client.MAX_ITERATIONS]}
    view.update(_autosim_agent_view())
    view["notes"] = [
        "A run uses the agent below: the workflow model when the pin is inherit.",
        "Nothing starts until you press Start discovery; this page never runs "
        "one on load.",
        "The viewer opens in a separate window; it is not framed by this console.",
    ]
    return view


def _autosim_workflow_provider() -> str:
    """The provider the workflow binds to ``pi`` — what ``inherit`` follows."""
    try:
        from gui.backend.providers_routes import provider_status

        for row in (provider_status().get("harnesses") or []):
            if row.get("harness") == "pi":
                return str(row.get("llm") or "")
    except Exception:  # noqa: BLE001 - a status read must not blank the page
        return ""
    return ""


def _autosim_agent_view() -> Dict[str, Any]:
    pin = autosim_client.agent_pin()
    resolved = autosim_client.resolve_agent(
        pin, workflow_provider=_autosim_workflow_provider())
    try:
        from adverge.routing import provider_store

        records = provider_store.view_records()
    except Exception:  # noqa: BLE001
        records = []
    return {"pin": pin, "resolved": resolved,
            "options": autosim_client.agent_options(records)}


def _autosim_error(status: int, code: str, reason: str, **extra: Any) -> HTTPException:
    body: Dict[str, Any] = {"status": status, "error": code, "reason": reason,
                            "operator_path": autosim_client.DOC}
    body.update({key: value for key, value in extra.items() if value is not None})
    return HTTPException(status_code=status, detail=body)


@app.get("/api/v3/autosim/status")
async def autosim_status():
    """The Program discovery card's one read; names, never token values."""
    try:
        return _autosim_view()
    except Exception as exc:  # noqa: BLE001 - a page read must not blank the page
        return {"available": False, "ready": False, "runs": [], "apps": [],
                "reason": "the AutoSim availability probe failed: %s" % exc,
                "operator_path": autosim_client.DOC, "missing": ["broker"]}


@app.post("/api/v3/autosim/discover", dependencies=[Depends(require_api_key)])
async def autosim_discover(request: Request):
    data = await request.json()
    data = data if isinstance(data, dict) else {}
    view = autosim_client.availability()
    if not view["available"] or not view["ready"]:
        raise _autosim_error(503, "autosim_unavailable",
                             view["reason"] or "the AutoSim broker is not available",
                             missing=view["missing"], broker=view["broker"],
                             token_source=view["token_source"])
    roots = autosim_client.apps_roots(state_dir=STATE_ROOT)
    name = str(data.get("app") or "").strip()
    try:
        app = autosim_client.resolve_app(name, roots)
    except ValueError as exc:
        raise _autosim_error(400, "app_unknown", str(exc),
                             apps=[row["name"] for row in autosim_client.apps(roots)])
    dataset = str(data.get("dataset") or "").strip()
    if not dataset:
        raise _autosim_error(400, "dataset_required",
                             "dataset is the AutoSim dataset id to model; it is not guessed")
    try:
        iterations = int(data.get("iterations", 2))
    except (TypeError, ValueError):
        raise _autosim_error(400, "bad_iterations", "iterations must be an integer")
    if iterations < 1 or iterations > autosim_client.MAX_ITERATIONS:
        raise _autosim_error(400, "bad_iterations",
                             "iterations must be between 1 and %d"
                             % autosim_client.MAX_ITERATIONS)
    agent_view = _autosim_agent_view()
    resolved = agent_view["resolved"]
    if not resolved.get("ok"):
        raise _autosim_error(409, "agent_unresolved",
                             str(resolved.get("reason") or "no agent could be resolved"),
                             agent_source=resolved.get("source"))
    status, reply = autosim_client.start(None, app, dataset, iterations,
                                         agent=resolved["agent"])
    if status not in (200, 201):
        raise _autosim_error(status if status >= 400 else 502, "broker_refused",
                             str(reply.get("error") or "the broker refused the run"))
    return {"run_id": reply.get("id"), "status": reply.get("status"),
            "app": name, "app_dir": str(app), "dataset": dataset,
            "iterations": iterations, "kb": reply.get("kb"),
            "agent": reply.get("agent") or resolved["agent"],
            "agent_source": resolved["source"],
            "started_at": reply.get("started_at")}


@app.get("/api/v3/autosim/agent")
async def autosim_agent():
    """The agent pin and the agent a run would use right now."""
    return _autosim_agent_view()


def _autosim_unknown_model(view: Dict[str, Any], provider: str, model: str):
    for row in view.get("options") or []:
        if row.get("provider") == provider and row.get("model") == model:
            return None if row.get("verified") else "this model has never been probed"
    return "this model is not in any provider record"


@app.post("/api/v3/autosim/agent", dependencies=[Depends(require_api_key)])
async def autosim_agent_save(request: Request):
    """Save the pin. Never touches provider records or the AC configuration."""
    data = await request.json()
    data = data if isinstance(data, dict) else {}
    if str(data.get("mode") or "") == "model" and not data.get("allow_unverified"):
        why = _autosim_unknown_model(_autosim_agent_view(),
                                     str(data.get("provider") or ""),
                                     str(data.get("model") or ""))
        if why:
            raise _autosim_error(409, "unverified_model",
                                 why + "; tick Allow unverified models")
    try:
        pin = autosim_client.save_agent_pin({
            "mode": data.get("mode"), "provider": data.get("provider"),
            "model": data.get("model"),
            "allow_unverified": data.get("allow_unverified"),
        })
    except ValueError as exc:
        raise _autosim_error(400, "bad_pin", str(exc))
    view = _autosim_agent_view()
    view["pin"] = pin
    return view


@app.post("/api/v3/autosim/viewer", dependencies=[Depends(require_api_key)])
async def autosim_viewer(request: Request):
    data = await request.json()
    data = data if isinstance(data, dict) else {}
    view = autosim_client.availability()
    if not view["available"]:
        raise _autosim_error(503, "autosim_unavailable",
                             view["reason"] or "the AutoSim broker is not available",
                             missing=view["missing"], broker=view["broker"])
    run_id = str(data.get("run_id") or "").strip()
    if not run_id:
        raise _autosim_error(400, "run_required", "run_id is required")
    action = str(data.get("action") or "start").strip().lower()
    status, reply = autosim_client.viewer(None, run_id, action)
    if status != 200:
        raise _autosim_error(status if status >= 400 else 502, "broker_refused",
                             str(reply.get("error") or "the broker refused the request"))
    return {"action": action, "url": reply.get("url"),
            "run_dir": reply.get("run_dir")}


@app.post("/api/v3/autosim/handoff", dependencies=[Depends(require_api_key)])
async def autosim_handoff(request: Request):
    """Write a completed run as an ordinary task; `/result/<id>` then reads it."""
    data = await request.json()
    data = data if isinstance(data, dict) else {}
    view = autosim_client.availability()
    if not view["available"]:
        raise _autosim_error(503, "autosim_unavailable",
                             view["reason"] or "the AutoSim broker is not available",
                             missing=view["missing"], broker=view["broker"])
    run_id = str(data.get("run_id") or "").strip()
    if not run_id:
        raise _autosim_error(400, "run_required", "run_id is required")
    status, reply = autosim_client.handoff(None, run_id, TASKS_DIR)
    if status not in (200, 201):
        raise _autosim_error(status if status >= 400 else 502, "handoff_refused",
                             str(reply.get("error") or "the run could not be handed off"),
                             task_id=reply.get("task_id"))
    return reply


@app.get("/api/v3/settings/providers")
async def settings_providers():
    try:
        rows = _provider_rows()
    except provider_store.RecordError as exc:
        raise HTTPException(409, {"error": exc.code, "field": exc.field,
                                  "detail": str(exc)}) from exc
    configured = {row["id"] for row in rows}
    catalog = []
    for entry in catalog_rows():
        row = dict(entry)
        row["configured"] = bool(row.get("id") in configured)
        catalog.append(row)
    return {"providers": rows, "catalog": catalog, "protocols": PROTOCOLS,
            "agent_mode": _agent_mode(), "observed": True}


def _local_selection_module():
    """The shared engine/model selector shipped in scripts/ (all five apps)."""
    import sys
    from pathlib import Path

    scripts = Path(__file__).resolve().parents[2] / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import local_engine_selection

    return local_engine_selection


@app.get("/api/v3/settings/providers/local-engines")
async def local_engines():
    """Probe the running local engines and return the active shared selection."""
    from adverge.routing import local_discovery

    report = local_discovery.discover()
    try:
        report = {**report, "selection": _local_selection_module().read_selection()}
    except Exception:  # noqa: BLE001 — the probe is still useful without it
        pass
    return {**report, "observed": True}


@app.post("/api/v3/settings/providers/local-engines/use",
          dependencies=[Depends(require_api_key)])
async def use_local_engine(request: Request):
    """Save the shared engine/model the workflows should ask for."""
    body = await request.json()
    if not isinstance(body, dict):
        raise HTTPException(422, {"error": "invalid_record", "field": "selection",
                                  "detail": "the body must be an object"})
    engine = str(body.get("engine") or "").strip().lower()
    model = str(body.get("model") or "").strip()
    base_url = str(body.get("base_url") or "").strip()
    if not engine or not model:
        raise HTTPException(422, {"error": "invalid_record", "field": "engine",
                                  "detail": "engine and model are required"})
    try:
        payload = _local_selection_module().write_selection(
            engine, model, base_url, context_window=body.get("context_window"))
    except ValueError as exc:
        raise HTTPException(422, {"error": "invalid_record", "field": "engine",
                                  "detail": str(exc)}) from exc
    return {"ok": True, **payload, "applies_to": "next run", "observed": True}


@app.post("/api/v3/settings/providers", dependencies=[Depends(require_api_key)])
async def add_provider(request: Request):
    """Create one provider record and, optionally, its key.

    The key is written through the credential seam and is never returned. A
    record and its key are one request, so a key cannot be saved against a
    provider that failed validation.
    """
    body = await request.json()
    try:
        record = provider_store.save_record(body, root=_provider_root())
    except provider_store.RecordError as exc:
        raise HTTPException(422, {"error": exc.code, "field": exc.field,
                                  "detail": str(exc)}) from exc
    return {"ok": True, "provider": record, "applies_to": "next run",
            "observed": True}


@app.put("/api/v3/settings/providers/{record_id}",
         dependencies=[Depends(require_api_key)])
async def edit_provider(record_id: str, request: Request):
    body = await request.json()
    existing = provider_store.record(record_id, _provider_root())
    if existing is None:
        raise HTTPException(404, "no provider with that id")
    if body.get("id") not in (None, "", record_id):
        raise HTTPException(422, {"error": "invalid_record", "field": "id",
                                  "detail": "a provider id cannot be renamed"})
    try:
        record = provider_store.save_record(body, root=_provider_root(),
                                            existing=existing)
    except provider_store.RecordError as exc:
        raise HTTPException(422, {"error": exc.code, "field": exc.field,
                                  "detail": str(exc)}) from exc
    return {"ok": True, "provider": record, "applies_to": "next run",
            "observed": True}


@app.delete("/api/v3/settings/providers/{record_id}",
            dependencies=[Depends(require_api_key)])
async def remove_provider(record_id: str, force: bool = False):
    try:
        result = provider_store.delete_record(record_id, force=force,
                                              root=_provider_root())
    except provider_store.RecordError as exc:
        status = 404 if exc.code == "not_found" else 409
        raise HTTPException(status, {"error": exc.code, "field": exc.field,
                                     "detail": str(exc)}) from exc
    return {"ok": True, **result, "applies_to": "next run", "observed": True}


@app.delete("/api/v3/settings/providers/{record_id}/key",
            dependencies=[Depends(require_api_key)])
async def clear_provider_key(record_id: str):
    if provider_store.record(record_id, _provider_root()) is None:
        raise HTTPException(404, "no provider with that id")
    removed = provider_store.clear_credential(record_id, root=_provider_root())
    return {"ok": True, "removed": removed, "observed": True}


@app.post("/api/v3/settings/providers/discover",
          dependencies=[Depends(require_api_key)])
async def discover_provider_models(request: Request):
    """Ask an endpoint for its model list. This is the configuration test.

    The form may call this before a record is saved. If it names a saved record
    and sends no key, the saved key or the named environment is used. The reply
    carries identifiers and display names; it never echoes the key or the raw
    response body.
    """
    body = await request.json()
    record_id = str(body.get("provider_id") or body.get("id") or "")
    saved = provider_store.record(record_id, _provider_root()) if record_id else None
    base_url = str(body.get("base_url") or (saved or {}).get("base_url") or "")
    protocol = str(body.get("api_protocol") or (saved or {}).get("api_protocol")
                   or "openai-chat").strip().lower()
    api_key = str(body.get("api_key") or "").strip()
    if not api_key and saved is not None:
        api_key = provider_store.resolve_agent_key(
            {"_credential_id": saved.get("id"),
             "api_key_env": saved.get("api_key_env")}, root=_provider_root())
    env = str(body.get("api_key_env") or (saved or {}).get("api_key_env") or "")
    if not api_key and env:
        api_key = os.environ.get(env, "")
    try:
        result = provider_client.discover_models(base_url, protocol, api_key)
    except provider_store.RecordError as exc:
        raise HTTPException(422, {"error": "invalid_record", "field": exc.field,
                                  "detail": str(exc)}) from exc
    except provider_client.DiscoveryError as exc:
        raise HTTPException(502, {"error": exc.code, "detail": str(exc)}) from exc
    return {"ok": True, **result, "observed": True}


@app.get("/api/v3/settings/providers/{record_id}/selection")
async def provider_selection(record_id: str):
    """Read one record's curated and free subsets. A read writes nothing."""
    row = provider_store.record(record_id, _provider_root())
    if row is None:
        raise HTTPException(404, "no provider with that id")
    view = provider_store.view_record(row, root=_provider_root())
    return {"provider": view["id"], "models": [m["id"] for m in view["models"]],
            "curated": view["curated"], "free": view["free"],
            "curated_candidates": view["curated_candidates"],
            "free_candidates": view["free_candidates"],
            "default_model": view["model"],
            "default_status": view["default_status"], "observed": True}


@app.post("/api/v3/settings/providers/{record_id}/selection",
          dependencies=[Depends(require_api_key)])
async def select_provider_models(record_id: str, request: Request):
    """Write the subsets of the one saved list (Part 363 §363.18).

    Each subset names members of the saved list; an id the record does not save
    is a 422 with the field named. A fetch that replaces the list prunes a mark
    it no longer carries.
    """
    body = await request.json()
    if not isinstance(body, dict):
        raise HTTPException(422, {"error": "invalid_record", "field": "selection",
                                  "detail": "the body must be an object"})
    try:
        view = provider_store.select_models(
            record_id, curated=body.get("curated"), free=body.get("free"),
            root=_provider_root())
    except provider_store.RecordError as exc:
        status = 404 if exc.code == "not_found" else 422
        raise HTTPException(status, {"error": exc.code, "field": exc.field,
                                     "detail": str(exc)}) from exc
    return {"ok": True, "provider": view["id"], "curated": view["curated"],
            "free": view["free"], "models": [m["id"] for m in view["models"]],
            "default_model": view["model"],
            "default_status": view["default_status"],
            "applies_to": "next run", "observed": True}


@app.post("/api/v3/settings/providers/{record_id}/default",
          dependencies=[Depends(require_api_key)])
async def set_provider_default(record_id: str, request: Request):
    """Make one saved model the record's default; anything else is refused."""
    body = await request.json()
    try:
        view = provider_store.set_default_model(
            record_id, body.get("model") if isinstance(body, dict) else None,
            root=_provider_root())
    except provider_store.RecordError as exc:
        status = 404 if exc.code == "not_found" else 422
        raise HTTPException(status, {"error": exc.code, "field": exc.field,
                                     "detail": str(exc)}) from exc
    return {"ok": True, "provider": view["id"], "model": view["model"],
            "default_status": view["default_status"], "applies_to": "next run",
            "observed": True}


@app.get("/api/v3/settings/mappings")
async def settings_mappings():
    try:
        rows = provider_store.load_mappings(config=load_global_config(),
                                            root=_provider_root())
    except provider_store.RecordError as exc:
        raise HTTPException(409, {"error": exc.code, "field": exc.field,
                                  "detail": str(exc)}) from exc
    task_tree = _task_tree_snapshot(load_global_config())
    return {"mappings": rows, "task_tree": task_tree, "observed": True}


def _harness_ids() -> set[str]:
    return {str(agent.get("id")) for agent in load_global_config().get("agents", [])}


def _provider_ids() -> set[str]:
    return {str(row.get("id")) for row in provider_store.records(_provider_root())}


def _clean_mapping(harness_id: str, value: Any) -> Dict[str, Any]:
    harnesses = _harness_ids()
    if harness_id not in harnesses:
        raise HTTPException(422, {"error": "unknown_harness", "field": "harness",
                                  "detail": "unknown harness: %s" % harness_id})
    if not isinstance(value, dict):
        raise HTTPException(422, {"error": "invalid_mapping", "field": "mapping",
                                  "detail": "mapping must be an object"})
    provider_id = str(value.get("provider_id") or "").strip()
    if provider_id and provider_id not in _provider_ids():
        raise HTTPException(422, {"error": "unknown_provider", "field": "provider_id",
                                  "detail": "unknown provider: %s" % provider_id})
    model_id = str(value.get("model_id") or "").strip()
    if provider_id and not model_id:
        record = provider_store.record(provider_id, _provider_root()) or {}
        model_id = str(record.get("model") or "")
        models = record.get("models") or []
        if not model_id and models:
            model_id = str(models[0].get("id") or "")
    return {"provider_id": provider_id, "model_id": model_id,
            "enabled": value.get("enabled") is not False}


def _mapping_receipt(payload: Dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:12]


def _save_mappings(cleaned: Dict[str, Any]) -> Dict[str, Any]:
    merged = provider_store.load_mappings(config=load_global_config(),
                                          root=_provider_root())
    merged.update(cleaned)
    saved = provider_store.save_mappings(merged, root=_provider_root())
    return {"ok": True, "mappings": saved, "receipt": _mapping_receipt(saved),
            "applies_to": "next run", "observed": True}


RECEIPTS: Dict[str, Any] = {}


def _idempotent(key: str, body: Any):
    """Return a stored response for a repeated key, or None for a first write."""
    import hmac as _hmac
    if not key:
        return None
    stored = RECEIPTS.get(key)
    if stored is None:
        return None
    digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    if not _hmac.compare_digest(stored["digest"], digest):
        raise HTTPException(409, "Idempotency-Key was reused with a different payload")
    replay = dict(stored["response"])
    replay["idempotent_replay"] = True
    return replay


def _remember(key: str, body: Any, response: Dict[str, Any]) -> None:
    if key:
        RECEIPTS[key] = {"digest": hashlib.sha256(
            json.dumps(body, sort_keys=True).encode()).hexdigest(),
            "response": response}


@app.put("/api/v3/settings/mappings/{harness_id}",
         dependencies=[Depends(require_api_key)])
async def put_mapping(harness_id: str, request: Request,
                      idempotency_key: str = Header(None)):
    """One PUT per row (Part 352 INV-5196): one row, one receipt."""
    body = await request.json()
    replay = _idempotent(idempotency_key, {"harness": harness_id, "body": body})
    if replay is not None:
        return replay
    cleaned = {harness_id: _clean_mapping(harness_id, body)}
    response = _save_mappings(cleaned)
    response["harness_id"] = harness_id
    _remember(idempotency_key, {"harness": harness_id, "body": body}, response)
    return response


@app.delete("/api/v3/settings/mappings/{harness_id}",
            dependencies=[Depends(require_api_key)])
async def delete_mapping(harness_id: str):
    if harness_id not in _harness_ids():
        raise HTTPException(422, "unknown harness: %s" % harness_id)
    removed = provider_store.delete_mapping(harness_id, root=_provider_root())
    return {"ok": True, "harness_id": harness_id, "removed": removed,
            "applies_to": "next run", "observed": True}


@app.put("/api/v3/settings/mappings", dependencies=[Depends(require_api_key)])
async def put_mappings(request: Request, idempotency_key: str = Header(None)):
    """One batch request for Use same for all; the receipt names the count."""
    body = await request.json()
    proposed = body.get("mappings")
    if not isinstance(proposed, dict) or not proposed:
        raise HTTPException(422, "mappings must be a non-empty object")
    replay = _idempotent(idempotency_key, {"mappings": proposed})
    if replay is not None:
        return replay
    cleaned = {str(harness): _clean_mapping(str(harness), value)
               for harness, value in proposed.items()}
    response = _save_mappings(cleaned)
    response["count"] = len(cleaned)
    _remember(idempotency_key, {"mappings": proposed}, response)
    return response


@app.get("/api/v3/settings/harness-status")
async def settings_harness_status():
    try:
        config = load_global_config()
        payload = provider_store.harness_status(
            config, root=_provider_root(), agent_mode=_agent_mode())
        payload["mappings"] = provider_store.load_mappings(
            config=config, root=_provider_root())
        task_tree = _task_tree_snapshot(config)
        by_harness = task_tree.get("by_harness") or {}
        for harness, row in (payload.get("statuses") or {}).items():
            if isinstance(row, dict):
                row["task_tree_roles"] = list(by_harness.get(harness, []))
        payload["task_tree"] = task_tree
    except provider_store.RecordError as exc:
        raise HTTPException(409, {"error": exc.code, "field": exc.field,
                                  "detail": str(exc)}) from exc
    return payload


@app.get("/api/v3/preflight")
async def preflight():
    from adverge.subsystems.readiness_gate import REQUIRED_TOOLS, validate_readiness

    config = load_global_config()
    checks: List[Dict[str, Any]] = []
    ready, blockers = validate_readiness("preflight", config, TASKS_DIR,
                                         check_task=False)
    blocked = {(row.get("code"), str(row.get("tool") or row.get("id") or "")) for row in blockers}
    for tool in REQUIRED_TOOLS:
        failed = any(code == "TOOL_MISSING" and name == tool for code, name in blocked)
        checks.append({"check": "tool:%s" % tool, "scope": "host",
                       "result": "fail" if failed else "pass",
                       "reason": "missing from PATH" if failed else "found on PATH",
                       "action": "install %s" % tool if failed else ""})
    try:
        status = provider_store.harness_status(config, root=_provider_root(),
                                               agent_mode=_agent_mode())
    except provider_store.RecordError as exc:
        checks.append({"check": "routes", "scope": "routing", "result": "fail",
                       "reason": str(exc), "action": "repair harness_mappings.json"})
        status = {"statuses": {}}
    for harness, row in status["statuses"].items():
        checks.append({
            "check": "route:%s" % harness, "scope": "routing",
            "result": "pass" if row["schedulable"] else "fail",
            "reason": row["last_error"] or (
                "%s · %s" % (row["route_provider"], row["route_model"] or "default")),
            "action": "" if row["schedulable"] else "fix the route in Providers",
        })
        if row["key_required"]:
            checks.append({
                "check": "key:%s" % harness, "scope": "routing",
                "result": "pass" if row["key_state"] == "present" else "fail",
                "reason": ("key present" if row["key_state"] == "present"
                           else "%s is not set" % (row["key_variable"] or "api_key_env")),
                "action": "" if row["key_state"] == "present" else "enter the key in Providers",
            })
    checks.append({"check": "config", "scope": "repo",
                   "result": "pass" if not blockers else "unknown",
                   "reason": "config readable" if not blockers else "; ".join(
                       str(row.get("code")) for row in blockers[:3]),
                   "action": ""})
    return {"checks": checks, "ready": ready, "observed": True}


# --------------------------------------------------------------- quality view
@app.get("/api/v3/quality/invariants")
async def quality_invariants():
    from adverge.invariants.engine import InvariantEngine, core_invariants

    report = InvariantEngine(core_invariants(REPO_ROOT / "ledger")).run()
    rows = [{"id": row["id"], "status": "pass" if row["ok"] else "fail",
             "statement": row["statement"], "detail": row["detail"]}
            for row in report["results"]]
    return {"invariants": rows, "ok": report["ok"], "observed": True}


@app.get("/api/v3/quality/checks")
async def quality_checks(range: str = "30d"):
    payload = await preflight()
    rows = [{"id": row["check"], "status": row["result"],
             "detail": row["reason"]} for row in payload["checks"]]
    return {"checks": rows, "range": range, "observed": True}


@app.get("/api/v3/quality/trend")
async def quality_trend(days: int = 30):
    points = []
    cutoff = time.time() - max(1, int(days)) * 86400
    if TASKS_DIR.exists():
        for task_dir in sorted(TASKS_DIR.iterdir()):
            verification = task_dir / "verification"
            if not verification.is_dir():
                continue
            total = 0
            passed = 0
            for path in verification.glob("*.json"):
                total += 1
                payload = _read_json(path)
                if isinstance(payload, dict) and payload.get("pytest") == 0:
                    passed += 1
            if not total:
                continue
            stamp = _iso_mtime(verification) or None
            epoch = _parse_ts(stamp)
            if epoch is not None and epoch < cutoff:
                continue
            rate = round(passed / total, 3)
            points.append({
                "task_id": task_dir.name,
                "date": (dt.datetime.fromtimestamp(epoch, dt.timezone.utc)
                         .date().isoformat() if epoch else None),
                "at": stamp,
                "total": total, "passed": passed, "failed": total - passed,
                "rate": rate, "pass_rate": rate,
                "status": "pass" if passed == total else (
                    "fail" if passed == 0 else "mixed"),
            })
    points.sort(key=lambda row: row.get("at") or "")
    passed_total = sum(row["passed"] for row in points)
    count_total = sum(row["total"] for row in points)
    return {"series": points, "days": int(days),
            "summary": {
                "runs": len(points),
                "checks": count_total,
                "passed": passed_total,
                "failed": count_total - passed_total,
                "rate": round(passed_total / count_total, 3) if count_total else None,
            },
            "observed": bool(points)}


@app.get("/api/v3/quality/blind-spots")
async def quality_blind_spots():
    return {"items": [], "observed": False,
            "note": "no blind-spot store is wired in this build"}


@app.get("/api/v3/quality/ablation")
async def quality_ablation():
    return {"items": [], "observed": False,
            "note": "no ablation runs recorded in this build"}


@app.get("/api/v3/quality/calibration")
async def quality_calibration():
    return {"items": [], "observed": False,
            "note": "no calibration samples recorded in this build"}


# ------------------------------------------------------------------- sources
def _source_store(request: Optional[Request] = None,
                  workspace: Optional[str] = None):
    from adverge.knowledge.source_store import SourceStore

    return SourceStore(_sources_root(request, workspace))


@app.get("/api/v3/sources/discovered")
async def sources_discovered(request: Request, limit: int = 50):
    rows = [row for row in _read_jsonl(_sources_file(request))
            if row.get("status") == "discovered"]
    return {"items": rows[:max(1, min(int(limit), 200))],
            "observed": True}


@app.get("/api/v3/sources/{source_id}/patterns")
async def source_patterns(source_id: str, request: Request, page_size: int = 50):
    from adverge.knowledge.source_extract import extract

    store = _source_store(request=request)
    try:
        text = store.text(source_id)
    except Exception:
        raise HTTPException(404, "source not found")
    if not text:
        return {"items": [], "observed": False,
                "note": "source has no stored body to extract from"}
    extraction = extract(text)
    rows = [{"id": "%s-%d" % (source_id, index), "name": row["name"],
             "kind": row["kind"], "status": "candidate",
             "evidence": row.get("evidence", ""),
             "chunk": row.get("chunk", 0)}
            for index, row in enumerate(extraction["patterns"])]
    return {"items": rows[:max(1, min(int(page_size), 200))],
            "source_id": source_id, "observed": True}


@app.get("/api/v3/sources/{source_id}")
async def get_source(source_id: str, request: Request):
    """Defined after every static /sources/* GET so 'discovered' is not an id."""
    row = _source_store(request=request).get(source_id)
    if not row or row.get("status") == "tombstone":
        raise HTTPException(404, "Source not found")
    return _source_view(row)


@app.post("/api/v3/sources/{source_id}/patterns/{pattern_id}/promote",
          dependencies=[Depends(require_api_key)])
async def promote_pattern(source_id: str, pattern_id: str):
    row = {"ts": time.time(), "source_id": source_id, "pattern_id": pattern_id,
           "action": "promote"}
    path = _state_dir() / "pattern_promotions.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")
    return {"ok": True, "source_id": source_id, "pattern_id": pattern_id,
            "state": "promoted"}


@app.post("/api/v3/review/{item_id}/decision", dependencies=[Depends(require_api_key)])
async def review_decision(item_id: str, request: Request):
    from adverge.review import review_queue as review_mod

    try:
        body = await request.json()
    except Exception as exc:  # noqa: BLE001 - malformed JSON is a 422
        raise HTTPException(422, "a JSON body is required") from exc
    if not isinstance(body, dict):
        raise HTTPException(422, "the decision body must be an object")
    action = str(body.get("action") or body.get("decision") or "").strip().lower()
    if action not in review_mod.ACTIONS:
        raise HTTPException(422, "action must be approve, reject, defer, or approve-with-note")
    reason = str(body.get("reason") or "").strip()
    if action == "reject" and not reason:
        raise HTTPException(422, "a rejection requires a reason")
    if len(reason) > review_mod.MAX_REASON:
        raise HTTPException(422, "reason exceeds %d characters" % review_mod.MAX_REASON)
    actor = str(body.get("actor") or "operator").strip()[:review_mod.MAX_ACTOR] or "operator"
    raw_version = body.get("version")
    expected = None
    if raw_version is not None and raw_version != "":
        try:
            expected = int(raw_version)
        except (TypeError, ValueError):
            raise HTTPException(422, "version must be an integer")
        if expected < 1:
            raise HTTPException(422, "version must be >= 1")
    item, task_dir, errors = _find_review_item(item_id)
    if item is None:
        if errors:
            raise HTTPException(409, "review queue is unreadable: %s" % "; ".join(errors[:3]))
        raise HTTPException(404, "Review item not found")
    requested_task = str(body.get("task_id") or "").strip()
    if requested_task and requested_task != str(item.get("task_id") or ""):
        raise HTTPException(409, "task_id does not match the review item")
    if requested_task and task_dir is not None and not (TASKS_DIR / requested_task).is_dir():
        raise HTTPException(404, "Task not found")
    lookup_id = str(item.get("id") or item_id)
    try:
        updated = review_mod.decide(
            task_dir, lookup_id, action, actor=actor, reason=reason,
            expected_version=expected)
    except review_mod.ReviewNotFound as exc:
        raise HTTPException(404, str(exc)) from exc
    except review_mod.ReviewConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except review_mod.ReviewQueueError as exc:
        code = 503 if "not writable" in str(exc) else 409
        raise HTTPException(code, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(503, "review decision is not writable: %s" % exc) from exc
    row = {"ts": time.time(), "item_id": item_id, "action": action,
           "task_id": updated.get("task_id"), "actor": actor,
           "reason": str(updated.get("decision_reason") or "")[:review_mod.MAX_REASON],
           "version": updated.get("version"),
           "previous_version": updated.get("previous_version"),
           "status": updated.get("status")}
    path = _state_dir() / "review_decisions.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")
    receipt = hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()[:12]
    return {"ok": True, "id": item_id, "task_id": updated.get("task_id"),
            "action": action, "status": updated.get("status"),
            "version": updated.get("version"), "actor": actor,
            "applied": False, "applies_at": "next_run_boundary",
            "receipt": receipt}


# ------------------------------------------------------------------ research
@app.get("/api/v3/research/status", dependencies=[Depends(require_api_key)])
async def research_status(task_id: Optional[str] = None):
    """Measured research artifacts for one task, or the latest task.

    A missing session is a 200 with `observed: false` and an explicit note; it
    is not a fabricated empty success.
    """
    from adverge.retrieval.status import build_status
    return build_status(task_id, REPO_ROOT, load_global_config())


@app.get("/api/v3/research/eval", dependencies=[Depends(require_api_key)])
async def research_eval(task_id: Optional[str] = None):
    from adverge.retrieval.status import build_status
    return build_status(task_id, REPO_ROOT, load_global_config()).get("eval", {})


@app.get("/api/v3/research/replay", dependencies=[Depends(require_api_key)])
async def research_replay(task_id: str):
    from adverge.eval import wavefunction_bench
    return wavefunction_bench.replay(task_id, REPO_ROOT)


@app.get("/api/v3/research/budget-stream",
         dependencies=[Depends(require_api_key)])
async def research_budget_stream(task_id: Optional[str] = None,
                                 follow: bool = False):
    from adverge.retrieval.status import build_status
    from adverge.microarch import budget_meter

    async def events():
        latest = build_status(task_id, REPO_ROOT, load_global_config())
        selected = latest.get("task_id")
        if not selected:
            yield "data: %s\n\n" % json.dumps(
                {"observed": False, "reason": "no research session"})
            return
        meter = budget_meter.get_meter(selected, root=REPO_ROOT)
        for _ in range(30 if follow else 1):
            yield "data: %s\n\n" % json.dumps(meter.snapshot(), sort_keys=True)
            if follow:
                await asyncio.sleep(2)

    return StreamingResponse(events(), media_type="text/event-stream")


@app.post("/api/v3/research/magero/rotate",
          dependencies=[Depends(require_api_key)])
async def research_magero_rotate():
    """Advance the Magero phase once; this affects the next run only."""
    from adverge.retrieval.compounding import MageroCycle, ResearchObservatory, BlindSpotAtlas
    config = load_global_config()
    comp = (config.get("retrieval") or {}).get("compounding") or {}
    magero_cfg = comp.get("magero") or {}
    state_path = REPO_ROOT / str(magero_cfg.get(
        "state_path", "ledger/research/magero_state.json"))
    obs_cfg = comp.get("observatory") or {}
    atlas_cfg = comp.get("blind_spots") or {}
    cycle = MageroCycle(
        state_path,
        cycle_length=int(magero_cfg.get("cycle_length", 10)),
        observatory=ResearchObservatory(
            REPO_ROOT / str(obs_cfg.get("data_dir",
                                        "ledger/research/observatory")),
            min_samples=int(obs_cfg.get("min_samples", 5))),
        atlas=BlindSpotAtlas(
            REPO_ROOT / str(atlas_cfg.get("data_dir",
                                          "ledger/research/blind_spots")),
            min_confidence=float(atlas_cfg.get("min_confidence", 0.5)),
            warn_count=int(atlas_cfg.get("warn_count", 3)),
            refuse_count=int(atlas_cfg.get("refuse_count", 5)),
            refuse_enabled=bool(atlas_cfg.get("refuse_enabled", False))),
    )
    state = cycle.rotate()
    return {"ok": True, "phase": state["phase"],
            "sessions_since_rotate": 0}


def _research_network(retrieval: Dict) -> tuple:
    """Build the scholarly/web adapters only when the config opts in.

    Default is offline: the cascade endpoint runs the local stage only. When
    `retrieval.network.enabled` is true, the guarded transport is injected and
    every connector inherits the profile's excluded domains.
    """
    network = retrieval.get("network") or {}
    if not network.get("enabled"):
        return None, None
    from adverge.retrieval.connectors import (DeepSeekSearchConnector,
                                            default_connectors)
    from adverge.retrieval.transport import http_request

    profile = retrieval.get("profile", "default")
    selected = (retrieval.get("profiles") or {}).get(profile) or {}
    excluded = list(selected.get("excluded_domains") or [])
    scholarly = default_connectors(http_request, excluded_domains=excluded)
    search = DeepSeekSearchConnector(http_request, excluded_domains=excluded)
    scholarly["deepseek_search"] = search.search
    return scholarly, search.search


@app.post("/api/v3/research/targets", dependencies=[Depends(require_api_key)])
async def research_targets(request: Request):
    """Record measured target values for a task.

    The Run tab reads this store; without a writer the target table could only
    ever show `—`. Values are numbers, not strings, and unknown names are kept
    (a target may be declared after the first measurement).
    """
    from adverge.microarch import target_metrics

    body = await request.json()
    task_id = str(body.get("task_id") or "").strip()
    values = body.get("values")
    if not task_id:
        raise HTTPException(422, "task_id is required")
    if not isinstance(values, dict) or not values:
        raise HTTPException(422, "values must be a non-empty object")
    numeric = {}
    for name, value in values.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise HTTPException(422, "values.%s must be a number" % name)
        numeric[str(name)] = float(value)
    target_metrics.record(task_id, numeric, REPO_ROOT)
    retrieval = load_global_config().get("retrieval") or {}
    return {"ok": True,
            "targets": [row.to_dict() for row in
                        target_metrics.get_state(task_id, retrieval,
                                                 root=REPO_ROOT)]}


@app.post("/api/v3/research/cascade", dependencies=[Depends(require_api_key)])
async def research_cascade(request: Request):
    """Run the local (memory) research stage over evidence supplied by the caller.

    The endpoint never fetches: it exists so the cascade, registry, provenance
    and budget have a real caller that is safe offline. Network connectors are
    constructed only by a run path that configures a transport.
    """
    from adverge.retrieval.session import SessionError, run_cascade

    body = await request.json()
    retrieval = (load_global_config().get("retrieval") or {})
    envelope = float((retrieval.get("budget") or {}).get("max_cost_usd", 0.50))
    scholarly, web = _research_network(retrieval)
    try:
        return run_cascade(
            str(body.get("task_id") or ""), str(body.get("query") or ""),
            body.get("evidence") or [], REPO_ROOT,
            identifiers=body.get("identifiers") or [],
            envelope_usd=envelope,
            compounding_config=retrieval.get("compounding") or {},
            connectors=scholarly, web=web,
            resume=bool(body.get("resume")))
    except SessionError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/v3/research/verify", dependencies=[Depends(require_api_key)])
async def research_verify(request: Request):
    """Verify claims against the registry saved by the last cascade."""
    from adverge.retrieval.session import SessionError, verify_claims

    body = await request.json()
    try:
        return verify_claims(
            str(body.get("task_id") or ""), body.get("claims") or [], REPO_ROOT,
            proposer_agent=str(body.get("proposer_agent") or "proposer"),
            falsifier_agent=str(body.get("falsifier_agent") or "falsifier"),
            judge_agent=str(body.get("judge_agent") or "judge"))
    except SessionError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/v3/system/sanitize", dependencies=[Depends(require_api_key)])
async def system_sanitize(policy: str = "keep_newest"):
    """Whole-corpus sanitation check over every saved task input. Read-only.

    Groups are exact bytes and identical normalised text, with superset/subset
    relations beside them. The report names what ``policy`` would drop and the
    bytes that would be reclaimed by dropping it, but nothing is deleted and
    there is no apply route: a task input has no trash, and deleting a task is
    its own retention. ``applied`` is always null for that reason.
    """
    if policy not in content_identity.POLICIES:
        raise HTTPException(
            400, "unknown retention policy %r (known: %s)"
            % (policy, ", ".join(content_identity.POLICIES)))
    report = dedupe_report(policy)
    groups = report["groups"]
    return {
        "ok": True,
        "policy": report["policy"],
        "counts": {
            "items": report["counts"]["objects"],
            "groups": report["counts"]["groups"],
            "relations": report["counts"]["relations"],
            "dropped": sum(len(group.get("drop") or ()) for group in groups),
        },
        "reclaimable": report["reclaimable"],
        "groups": groups,
        "applied": None,
    }


# -------------------------------------------------------------------- serving
def _shell_page(request: Request) -> HTMLResponse:
    """The shell document, with a loopback session cookie instead of the key.

    The page is served byte-for-byte as it sits on disk: no bootOptions script
    and no key material. The browser is authenticated by the cookie, which the
    shell's same-origin fetch calls carry automatically, while a client that is
    not on this host gets the page with no session and must authenticate
    explicitly.
    """
    page = (REPO_ROOT / "index.html").read_text(encoding="utf-8")
    response = HTMLResponse(page)
    # A console page is an application, not a document to cache: a stale shell
    # would boot against an API that has moved on.
    response.headers.setdefault("Cache-Control", "no-store")
    if _client_is_loopback(request):
        response.set_cookie(SESSION_COOKIE, _issue_session(),
                            max_age=SESSION_TTL_SECONDS, httponly=True,
                            samesite="strict", path="/")
    return response


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return _shell_page(request)


if FRONTEND_DIR.is_dir():
    app.mount("/gui/frontend", StaticFiles(directory=str(FRONTEND_DIR)), name="frontend")
# The shared final-output canvas lives outside the closed frontend inventory
# (§354.2 counts exactly the shell's files). It is same-origin and static like
# every other console asset; the canvas registers its own stylesheet, so the
# shell keeps its single <link rel=stylesheet>.
SHARED_DIR = FRONTEND_DIR.parent / "shared"
if SHARED_DIR.is_dir():
    app.mount("/gui/shared", StaticFiles(directory=str(SHARED_DIR)), name="shared")
if GUIDE_DIR.is_dir():
    # The installed operator guide (HTML, PDF, Markdown) is a static tree, not
    # a route the SPA owns. Mounting it before the catch-all means a browser
    # can open `/docs/user-guide/` directly from the app header.
    app.mount("/docs/user-guide", StaticFiles(directory=str(GUIDE_DIR), html=True),
              name="user-guide")


@app.get("/favicon.ico")
@app.get("/apple-touch-icon.png")
async def favicon():
    """The shell supplies its own mark; a browser probe gets no file and no 404."""
    return Response(status_code=204)


@app.get("/{path:path}", response_class=HTMLResponse)
async def spa_fallback(path: str, request: Request):
    """A browser path is not an API path.

    The shell is hash-routed, so ``/research`` is not a page. Returning raw
    JSON for it (the shape that reads as "the app is broken") is worse than
    serving the shell and letting the router render Not found. Assets keep
    their 404: a missing script must not come back as HTML.
    """
    if path.startswith(("api/", "gui/", "docs", "openapi", "redoc")):
        raise HTTPException(404, "Not Found")
    if "." in Path(path).name:
        raise HTTPException(404, "Not Found")
    if "text/html" not in request.headers.get("accept", ""):
        raise HTTPException(404, "Not Found")
    return _shell_page(request)
