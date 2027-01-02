"""PeerForge CLI — a thin HTTP client (Part 14, SYS-13).

No business logic lives here: every command calls the service and prints the
result. A missing service is a clear error and exit 1, never a traceback.
``serve`` and ``doctor`` are local commands because they operate the daemon and
the build, not a task. PART 379 adds two more local operations that must touch
the operator's real repository: `run --mode swarm_sequential` executes the
chain in-process (it needs the operator's git worktrees and branches, not the
service's queue), and `apply <task_id>` fast-forwards the operator's branch.
Neither duplicates chain logic: both call `adverge.runner`.
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import subprocess
import urllib.request
import uuid
from pathlib import Path
from typing import Any, List, Optional

from adverge.ingest.identity import POLICIES as RETENTION_POLICIES
from adverge.modes.aliases import normalize_mode
from adverge.modes.registry import PORTED_MODES, SELECTABLE_MODES
from adverge.orchestration import capabilities as capabilities_layer

VERSION = "9.10"
#: The dispatch table, kept whole: a legacy capability id still runs.
MODES = PORTED_MODES
#: What ``--mode`` offers. Batch/RSI/System are reached through
#: ``--capability``; naming their legacy mode id is accepted with a warning.
MODE_CHOICES = SELECTABLE_MODES
CAPABILITY_CHOICES = capabilities_layer.available_ids()


def _mode_arg(value: str) -> str:
    """Canonical AC mode, or a legacy capability id kept for compatibility."""
    canonical = normalize_mode(value)
    if canonical in MODE_CHOICES:
        return canonical
    if capabilities_layer.normalize(canonical):
        print("Deprecated: %s" % capabilities_layer.deprecation(canonical)["message"],
              file=sys.stderr)
        return canonical
    raise argparse.ArgumentTypeError(
        "unknown mode %r; AC modes: %s (Batch/RSI/System are capabilities: "
        "--capability {%s})" % (value, ", ".join(MODE_CHOICES),
                                ",".join(CAPABILITY_CHOICES)))


def api_base() -> str:
    return os.environ.get("ADVERGE_API_BASE", "http://localhost:8765/api/v3").rstrip("/")


_LOOPBACK_COOKIES: dict[str, str] = {}


def _loopback_origin() -> str:
    """Origin for a loopback API base, or '' for a non-loopback base."""
    parsed = urllib.parse.urlparse(api_base())
    if parsed.scheme not in ("http", "https"):
        return ""
    host = (parsed.hostname or "").lower()
    if host not in ("127.0.0.1", "localhost", "::1", "::ffff:127.0.0.1"):
        return ""
    netloc = parsed.netloc
    return "%s://%s" % (parsed.scheme, netloc)


def _loopback_session_cookie(force: bool = False) -> str:
    """Trade loopback access for the console's HttpOnly session cookie.

    The installed coding service runs as the ``peerforge`` user and keeps its
    bearer key under a private state directory that the operator cannot read.
    Browser consoles already authenticate through the existing same-origin
    cookie; headless clients on the same loopback interface use the same
    mechanism when a bearer key is absent or rejected. No key material is read
    or printed here.
    """
    origin = _loopback_origin()
    if not origin:
        return ""
    cached = _LOOPBACK_COOKIES.get(origin, "")
    if cached and not force:
        return cached
    try:
        request = urllib.request.Request(
            origin + "/", headers={"Accept": "text/html"})
        with urllib.request.urlopen(request, timeout=10) as response:
            headers = getattr(response, "headers", None)
            values = []
            if headers is not None:
                if hasattr(headers, "get_all"):
                    values = headers.get_all("Set-Cookie") or []
                else:
                    one = headers.get("Set-Cookie")
                    values = [one] if one else []
    except (OSError, urllib.error.URLError, http.client.HTTPException):
        return ""
    for value in values:
        for part in str(value).split(";"):
            token = part.strip()
            if token.startswith("pf_console_session="):
                cookie = token
                _LOOPBACK_COOKIES[origin] = cookie
                return cookie
    return ""


def api_key() -> str:
    """Headless bearer key: env first, then the documented 0600 key file."""
    key = os.environ.get("ADVERGE_API_KEY", "")
    if key:
        return key
    try:
        from adverge.tui_views.model import resolve_auth
        return str(resolve_auth().get("key") or "")
    except Exception:
        return ""


# The one-shot --workspace value for this CLI invocation (never persisted).
_CLI_WORKSPACE: Optional[str] = None


def _workspace_header() -> str:
    return (_CLI_WORKSPACE or os.environ.get("ADVERGE_WORKSPACE", "") or "").strip()


def _split_workspace_arg(argv: list[str]) -> tuple[list[str], Optional[str]]:
    """Accept --workspace anywhere (before or after the subcommand)."""
    cleaned: list[str] = []
    found: Optional[str] = None
    index = 0
    while index < len(argv):
        token = argv[index]
        if token == "--workspace":
            if index + 1 < len(argv):
                found = argv[index + 1]
                index += 2
                continue
        elif token.startswith("--workspace="):
            found = token.split("=", 1)[1]
            index += 1
            continue
        cleaned.append(token)
        index += 1
    return cleaned, found


def _native_get(endpoint: str, timeout: int = 10):
    """PART 366: answer a read through `pf-cli get <path>`, or None.

    The binary takes its base and key from `ADVERGE_API_BASE` / `ADVERGE_API_KEY`,
    the same variables this CLI reads, so neither is on a command line. Any
    anomaly — absent binary, non-zero exit, unreadable JSON — returns None and the
    urllib path below runs, including its HTTPError mapping.
    """
    try:
        from adverge.native import matrix as _native
    except Exception:
        return None
    binary = getattr(_native, "_binary", lambda: None)()
    if binary is None:
        return None
    probe = Path(str(binary)).with_name("pf-cli")
    if not probe.is_file():
        return None
    # Split the base ourselves: the service is mounted under a path prefix, and the
    # binary derives its own from a base it is given. Passing the origin and the full
    # path keeps the request identical to the urllib one below — a first version
    # handed over the whole base and the binary requested /status/<id>, dropping the
    # /api/v3 prefix.
    base = api_base()
    origin, _, mount = base.partition("://")
    host_and_port, _, path = ("", "", "")
    if origin:
        host_and_port, _, path = origin.partition("/")
    request_path = ("/" + path.strip("/") + endpoint) if path else endpoint
    env = dict(os.environ)
    env["ADVERGE_API_BASE"] = (origin + "://" + host_and_port) if origin else base
    env["ADVERGE_API_KEY"] = api_key()
    try:
        done = subprocess.run([str(probe), "get", request_path], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=timeout, env=env)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    try:
        return json.loads(done.stdout.decode("utf-8", "replace") or "{}")
    except ValueError:
        return None


def _request(method: str, endpoint: str, payload: Optional[dict] = None,
             timeout: int = 10) -> Any:
    if method == "GET":
        native = _native_get(endpoint, timeout)
        if native is not None:
            return native
    url = api_base() + endpoint
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    key = api_key()
    if key:
        headers["Authorization"] = "Bearer %s" % key
    workspace = _workspace_header()
    if workspace:
        headers["X-PeerForge-Workspace"] = workspace

    def send(extra: Optional[dict] = None) -> Any:
        request_headers = dict(headers)
        if extra:
            request_headers.update(extra)
        request = urllib.request.Request(url, data=data, method=method,
                                         headers=request_headers)
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8") or "{}")

    try:
        return send()
    except urllib.error.HTTPError as exc:
        if exc.code == 401 and _loopback_origin():
            cookie = _loopback_session_cookie(force=True)
            if cookie:
                try:
                    return send({"Cookie": cookie})
                except urllib.error.HTTPError as exc2:
                    exc = exc2
        body = exc.read().decode("utf-8", errors="replace")[:500]
        retry = ""
        try:
            header = exc.headers.get("Retry-After") if exc.headers else None
        except Exception:
            header = None
        if header:
            retry = " [Retry-After: %s]" % header
        raise SystemExit("ERROR: %s %s -> HTTP %s: %s%s" % (
            method, endpoint, exc.code, body, retry))
    except (urllib.error.URLError, http.client.HTTPException) as exc:
        raise SystemExit("ERROR: PeerForge service not running on %s (%s)"
                         % (api_base(), getattr(exc, "reason", exc)))


def api_get(endpoint: str) -> Any:
    return _request("GET", endpoint)


def api_post(endpoint: str, payload: Optional[dict] = None) -> Any:
    return _request("POST", endpoint, payload or {})


def api_put(endpoint: str, payload: Optional[dict] = None) -> Any:
    return _request("PUT", endpoint, payload or {})


def api_delete(endpoint: str) -> Any:
    return _request("DELETE", endpoint, None)


def api_post_multipart(endpoint: str,
                       fields: Optional[dict] = None,
                       files: Optional[List[tuple]] = None,
                       timeout: int = 30) -> Any:
    """POST one multipart form using the same base/auth/error contract.

    ``files`` is a list of ``(field_name, filename, bytes)`` tuples. The TUI
    uses this for the existing ``/sources/files`` upload route without adding
    a requests dependency or writing a temporary file.
    """
    boundary = "----peerforge-" + uuid.uuid4().hex
    chunks: List[bytes] = []
    for name, value in (fields or {}).items():
        chunks.append(("--%s\r\n" % boundary).encode("utf-8"))
        chunks.append(('Content-Disposition: form-data; name="%s"\r\n\r\n'
                       % str(name)).encode("utf-8"))
        chunks.append(str(value).encode("utf-8"))
        chunks.append(b"\r\n")
    for entry in files or []:
        field_name, filename, content = entry
        safe = (str(filename).replace('"', "'").replace("\r", "")
                .replace("\n", ""))
        chunks.append(("--%s\r\n" % boundary).encode("utf-8"))
        chunks.append(('Content-Disposition: form-data; name="%s"; filename="%s"\r\n'
                       % (str(field_name), safe)).encode("utf-8"))
        chunks.append(b"Content-Type: application/octet-stream\r\n\r\n")
        chunks.append(bytes(content))
        chunks.append(b"\r\n")
    chunks.append(("--%s--\r\n" % boundary).encode("utf-8"))
    body = b"".join(chunks)
    headers = {
        "Accept": "application/json",
        "Content-Type": "multipart/form-data; boundary=%s" % boundary,
    }
    key = api_key()
    if key:
        headers["Authorization"] = "Bearer %s" % key
    workspace = _workspace_header()
    if workspace:
        headers["X-PeerForge-Workspace"] = workspace
    def send(extra: Optional[dict] = None) -> Any:
        request_headers = dict(headers)
        if extra:
            request_headers.update(extra)
        request = urllib.request.Request(api_base() + endpoint, data=body,
                                         method="POST", headers=request_headers)
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8") or "{}")

    try:
        return send()
    except urllib.error.HTTPError as exc:
        if exc.code == 401 and _loopback_origin():
            cookie = _loopback_session_cookie(force=True)
            if cookie:
                try:
                    return send({"Cookie": cookie})
                except urllib.error.HTTPError as exc2:
                    exc = exc2
        raw = exc.read().decode("utf-8", errors="replace")[:500]
        retry = ""
        try:
            header = exc.headers.get("Retry-After") if exc.headers else None
        except Exception:
            header = None
        if header:
            retry = " [Retry-After: %s]" % header
        raise SystemExit("ERROR: POST %s -> HTTP %s: %s%s" % (
            endpoint, exc.code, raw, retry))
    except (urllib.error.URLError, http.client.HTTPException) as exc:
        raise SystemExit("ERROR: PeerForge service not running on %s (%s)"
                         % (api_base(), getattr(exc, "reason", exc)))


# --------------------------------------------------------------- output UX
# The CLI is the fourth interface (web, native, TUI, CLI). It gets the same
# facts as the shell, formatted for a terminal, and it never invents a value:
# a missing number is an em dash, and --json always prints the raw payload.

ANSI = {
    "reset": "\033[0m", "dim": "\033[2m", "bold": "\033[1m",
    "cyan": "\033[36m", "green": "\033[32m", "amber": "\033[33m",
    "red": "\033[31m", "violet": "\033[35m",
}


def _colour(name: str, text: str) -> str:
    if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
        return text
    return ANSI.get(name, "") + text + ANSI["reset"]


def _json_out(args, data: Any) -> bool:
    if getattr(args, "json", False):
        print(json.dumps(data, indent=2, sort_keys=True))
        return True
    return False


def _fmt_money(value: Any) -> str:
    return "$%.4f" % value if isinstance(value, (int, float)) else "—"


def _fmt_num(value: Any) -> str:
    return f"{int(value):,}" if isinstance(value, (int, float)) else "—"


def _fmt_bytes(value: Any) -> str:
    """Bytes as one short word, the same shape the storage cell prints."""
    if not isinstance(value, (int, float)) or value < 0:
        return "—"
    amount = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if amount < 1024 or unit == "TB":
            return ("%d B" % amount) if unit == "B" else ("%.1f %s" % (amount, unit))
        amount /= 1024.0
    return "—"


def _fmt_duration_ms(value: Any) -> str:
    if not isinstance(value, (int, float)):
        return "—"
    seconds = max(0, int(value / 1000))
    if seconds < 60:
        return "%ds" % seconds
    minutes, seconds = divmod(seconds, 60)
    if minutes < 60:
        return "%dm %ds" % (minutes, seconds)
    hours, minutes = divmod(minutes, 60)
    return "%dh %dm" % (hours, minutes)


def _fmt_time(value: Any) -> str:
    return str(value).replace("T", " ").replace("Z", "")[:19] if value else "—"


def _table(headers: list[str], rows: list[list[Any]], *, right: set[int] = frozenset()) -> str:
    string_rows = [[("" if cell is None else str(cell)) for cell in row] for row in rows]
    widths = [len(str(header)) for header in headers]
    for row in string_rows:
        for index, cell in enumerate(row):
            widths[index] = max(widths[index], len(cell))
    def line(cells):
        return "  ".join(
            (cell.rjust(widths[index]) if index in right else cell.ljust(widths[index]))
            for index, cell in enumerate(cells)).rstrip()
    out = [_colour("dim", line([str(header).upper() for header in headers]))]
    out.append(_colour("dim", "  ".join("─" * width for width in widths)))
    for row in string_rows:
        out.append(line(row))
    return "\n".join(out)


def _status_word(value: Any) -> str:
    word = str(value or "unknown").lower()
    if word in ("completed", "winner_selected", "pass", "passed", "ok", "routable"):
        return _colour("green", word)
    if word in ("failed", "error", "offline", "blocked", "reject", "rejected"):
        return _colour("red", word)
    if word in ("running", "active", "queued", "polling", "pending", "mixed"):
        return _colour("amber", word)
    return word


def _add_json(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    parser.add_argument("--json", action="store_true", help="print the raw API payload")
    return parser


def _adversarial(args) -> int:
    """Run the harness-neutral adversarial code-review gate locally."""
    from adverge.adversarial import cli as adversarial_cli

    argv = list(getattr(args, "adversarial_args", []) or [])
    if not argv:
        argv = ["--help"]
    return int(adversarial_cli.main(argv))


def _literature(args) -> int:
    """Local literature provenance commands (no service round-trip)."""
    from adverge.literature import cli as literature_cli

    argv = list(getattr(args, "literature_args", []) or [])
    if not argv:
        argv = ["--help"]
    return int(literature_cli.main(argv))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="adverge",
                                     description="PeerForge Adverge v%s CLI" % VERSION)
    parser.add_argument(
        "--workspace", metavar="PATH", default=None,
        help="Use this design workspace for one run (absolute, writable, contains "
             ".peerforge-workspace.json); never persisted")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Submit a task")
    run.add_argument("--workspace", metavar="PATH", default=argparse.SUPPRESS,
                     help="One-shot design workspace path (not persisted)")
    # `--sequence` takes nargs="+", so it consumes anything positional that
    # follows it. `--task` gives the description an unambiguous home:
    #   adverge run --mode swarm_sequential --sequence pi hermes --task "..."
    run.add_argument("description", nargs="?", default=None,
                     help="Task description or path to task.md "
                          "(or pass --task; required when --sequence is used)")
    run.add_argument("--task", default=None,
                     help="Task description, for when --sequence would swallow "
                          "the positional argument")
    run.add_argument("--mode", default="swarm_convergence",
                    type=_mode_arg)
    run.add_argument("--topology", default=None,
                    choices=["complete", "mesh", "federated", "parallel_paths",
                             "ring", "star", "debate"],
                    help="Swarm communication topology for cross-critique.")
    run.add_argument("--capability", default=None, choices=CAPABILITY_CHOICES,
                    help="Run an integral capability (Batch/RSI/System). These are "
                         "orchestration layers, not AC modes.")
    run.add_argument("--profile", default=None,
                     choices=["full", "balanced", "fast", "custom"])
    run.add_argument("--agents", nargs="+")
    run.add_argument("--partial-roles", nargs=3, metavar=("GEN", "TEST", "FIX"))
    run.add_argument("--main-agent")
    run.add_argument("--sidekick-agent")
    run.add_argument("--decomposer")
    run.add_argument("--inner-mode", type=_mode_arg)
    run.add_argument("--outer-mode", type=_mode_arg)
    run.add_argument("--idempotency-key")
    run.add_argument("--wait", action="store_true",
                     help="wait for the queued run to finish and print its final status")
    run.add_argument("--sequence", nargs="+", metavar="AGENT",
                     help="swarm_sequential order: agent ids or harness names "
                          "(comma- or space-separated)")
    run.add_argument("--ac-utility", dest="ac_utility", action="store_true",
                     default=None,
                     help="use the selected mode/utility overrides for utility stages")
    run.add_argument("--no-ac-utility", dest="ac_utility", action="store_false",
                     help="run utility stages as Swarm · Solo")
    run.add_argument("--utility-mode", dest="utility_modes", action="append",
                     default=[], metavar="STAGE=MODE",
                     help="override one utility stage mode (query_understanding, "
                          "decision_model, audit, autosim)")

    apply_parser = sub.add_parser(
        "apply", help="Fast-forward the operator branch to a chain's winner")
    apply_parser.add_argument("task_id")
    keep_group = apply_parser.add_mutually_exclusive_group()
    keep_group.add_argument("--keep-branch", action="store_true",
                            help="keep seq/<task_id> and its retention refs")
    keep_group.add_argument("--delete-branch", action="store_true",
                            help="delete the chain branch after the merge")
    _add_json(apply_parser)

    for name, help_text in (("status", "Show one task"), ("stop", "Stop one task"),
                            ("session-export", "Export a session as JSON"),
                            ("review", "Show one review item")):
        command = sub.add_parser(name, help=help_text)
        command.add_argument("task_id" if name != "review" else "item_id")
        _add_json(command)

    watch = sub.add_parser("watch", help="Follow one task until it stops")
    watch.add_argument("task_id")
    watch.add_argument("--interval", type=float, default=2.0)
    _add_json(watch)

    _add_json(sub.add_parser("list", help="List tasks"))
    _add_json(sub.add_parser("runs", help="List tasks (alias of list)"))
    obs = sub.add_parser("observability",
                         help="Dense workflow projection: flow, events, jobs, files")
    obs.add_argument("--window", type=int, default=1440,
                     help="look-back window in minutes (default 1440)")
    obs.add_argument("--limit", type=int, default=200)
    _add_json(obs)
    _add_json(sub.add_parser("providers", help="Show provider records and harness routes"))
    provider = sub.add_parser("provider", help="Add, edit, delete, or bind a provider record")
    provider_sub = provider.add_subparsers(dest="provider_command", required=True)
    add = provider_sub.add_parser("add", help="Create a provider record, optionally with its key")
    add.add_argument("--id", required=True)
    add.add_argument("--provider", default="")
    add.add_argument("--display-name", default="")
    add.add_argument("--base-url", required=True)
    add.add_argument("--protocol", default="openai-chat",
                     choices=["openai-chat", "openai-responses", "anthropic-messages"])
    add.add_argument("--model", action="append", default=[], metavar="ID")
    add.add_argument("--api-key-env", default="")
    add.add_argument("--api-key", default="", help="Key value; prefer --api-key-stdin")
    add.add_argument("--api-key-stdin", action="store_true",
                     help="Read the key from standard input")
    add.add_argument("--no-key-required", action="store_true")
    _add_json(add)
    edit = provider_sub.add_parser("edit", help="Edit one provider record; a blank key keeps the stored one")
    edit.add_argument("id")
    edit.add_argument("--provider", default=None)
    edit.add_argument("--display-name", default=None)
    edit.add_argument("--base-url", default=None)
    edit.add_argument("--protocol", default=None,
                      choices=["openai-chat", "openai-responses", "anthropic-messages"])
    edit.add_argument("--model", action="append", default=None, metavar="ID")
    edit.add_argument("--api-key-env", default=None)
    edit.add_argument("--api-key", default="", help="Key value; prefer --api-key-stdin")
    edit.add_argument("--api-key-stdin", action="store_true")
    edit.add_argument("--clear-key", action="store_true")
    _add_json(edit)
    remove = provider_sub.add_parser("delete", help="Delete one provider record")
    remove.add_argument("id")
    remove.add_argument("--force", action="store_true",
                        help="Unbind its harnesses first")
    _add_json(remove)
    key = provider_sub.add_parser("key", help="Set or clear the stored key for a record")
    key.add_argument("id")
    key.add_argument("--api-key", default="", help="Key value; prefer --api-key-stdin")
    key.add_argument("--api-key-stdin", action="store_true")
    key.add_argument("--clear", action="store_true")
    _add_json(key)
    discover = provider_sub.add_parser("discover", help="Fetch a provider's available models")
    discover.add_argument("id", nargs="?", default="")
    discover.add_argument("--base-url", default="")
    discover.add_argument("--save", action="store_true",
                          help="Store the fetched list on the record (needs an id)")
    discover.add_argument("--default-model", default="",
                          help="with --save: the record's default model (default: keep the "
                               "current one when it is in the list, else the first row)")
    discover.add_argument("--protocol", default=None,
                          choices=["openai-chat", "openai-responses", "anthropic-messages"])
    _add_json(discover)
    select = provider_sub.add_parser(
        "select", help="Show or set a record's curated and free model subsets")
    select.add_argument("id")
    select.add_argument("--curated", default=None, metavar="A,B",
                        help="comma-separated model ids; each must be in the saved list")
    select.add_argument("--free", default=None, metavar="A,B",
                        help="comma-separated model ids; each must be in the saved list")
    _add_json(select)
    bind = provider_sub.add_parser("bind", help="Route one harness to a provider and model")
    bind.add_argument("harness")
    bind.add_argument("--provider", required=True)
    bind.add_argument("--model", default="")
    bind.add_argument("--disable", action="store_true")
    _add_json(bind)
    unbind = provider_sub.add_parser("unbind", help="Return one harness to its config entry")
    unbind.add_argument("harness")
    _add_json(unbind)
    _add_json(sub.add_parser("preflight", help="Show why a run will or will not start"))
    prune = sub.add_parser(
        "prune", help="Delete what past runs left behind (a dry run unless --yes)")
    prune.add_argument("--older-than", type=float, default=None, metavar="DAYS",
                       help="only runs whose directory is at least this old")
    prune.add_argument("--state", default="",
                       help="comma-separated run states, e.g. blocked,failed")
    prune.add_argument("--keep", type=int, default=3,
                       help="protect the newest N runs (default 3)")
    prune.add_argument("--include-provenance", action="store_true",
                       help="also delete task.md, receipts and membership: this forgets the run")
    prune.add_argument("--yes", action="store_true",
                       help="apply the deletion; without it nothing is removed")
    prune.add_argument("--reason", default="",
                       help="recorded in prune_log.jsonl beside the runs")
    _add_json(prune)
    _add_json(sub.add_parser("storage", help="Show measured corpus and state totals"))
    sanitize = sub.add_parser(
        "sanitize",
        help="Scan every saved task input for duplicates (read-only)")
    sanitize.add_argument(
        "--policy", default="keep_newest", choices=list(RETENTION_POLICIES),
        help="retention policy the report measures (default keep_newest)")
    sanitize.add_argument(
        "--apply", action="store_true",
        help="refused: task inputs have no trash; a scan never deletes one")
    _add_json(sanitize)
    cost = sub.add_parser("cost", help="Show spend, tokens, and budget")
    cost.add_argument("--window", default="all",
                      choices=["today", "7d", "30d", "all"])
    _add_json(cost)
    quality = sub.add_parser("quality", help="Show quality measures")
    quality.add_argument("view", nargs="?", default="summary",
                         choices=["summary", "invariants", "checks", "trend",
                                  "blind-spots", "ablation", "calibration"])
    _add_json(quality)
    sources = sub.add_parser("sources", help="List the reference library")
    sources.add_argument("--status", default="")
    sources.add_argument("--kind", default="")
    sources.add_argument("--q", default="")
    _add_json(sources)
    review_queue = sub.add_parser("review-queue", help="List review items")
    review_queue.add_argument("--status", default="pending",
                              choices=["pending", "history", "all"])
    _add_json(review_queue)
    review_decide = sub.add_parser("review-decide", help="Record a review decision")
    review_decide.add_argument("item_id")
    review_decide.add_argument("--action", required=True,
                               choices=["approve", "reject", "defer",
                                        "approve-with-note"])
    review_decide.add_argument("--reason", default="")
    _add_json(review_decide)
    budget = sub.add_parser("budget", help="Show or set the soft budget")
    budget.add_argument("usd", nargs="?", type=float)
    _add_json(budget)
    migrate = sub.add_parser("migrate-memory", help="Populate the unified memory tree")
    migrate.add_argument("--dry-run", action="store_true")

    info = sub.add_parser("info", help="Show service metadata")
    info.add_argument("--json", action="store_true")
    sub.add_parser("schema", help="Show the task JSON schema")
    capabilities = sub.add_parser("capabilities", help="Show active features")
    capabilities.add_argument("--json", action="store_true")

    rsi = sub.add_parser("rsi-run", help="Start the RSI meta-loop")
    rsi.add_argument("description")
    rsi.add_argument("--inner-mode", default="swarm_convergence",
                     type=normalize_mode, choices=MODES)
    rsi.add_argument("--outer-mode", default="swarm_convergence",
                     type=normalize_mode, choices=MODES)

    release = sub.add_parser("release-gate", help="Run the benchmark release gate")
    release.add_argument("--benchmark", required=True)

    bench = sub.add_parser("benchmark-adversarial", help="Run the adversarial benchmark")
    bench.add_argument("--benchmark", required=True,
                       help="directory of benchmark cases")
    bench.add_argument("--mode", default="swarm_convergence",
                       type=normalize_mode, choices=MODES)
    bench.add_argument("--output")
    bench.add_argument("--expensive-agent")
    _add_json(bench)

    _add_json(sub.add_parser("report", help="Show the knowledge summary"))
    query = sub.add_parser("query", help="Query ledger patterns")
    query.add_argument("--failures", action="store_true")
    query.add_argument("--limit", type=int, default=10)
    _add_json(query)

    tui = sub.add_parser("tui",
                         help="Read-only terminal console: rail, focus, inspector")
    tui.add_argument("--workspace", metavar="PATH", default=argparse.SUPPRESS,
                     help="One-shot design workspace path (not persisted)")
    tui.add_argument("--once", action="store_true",
                     help="render one frame to stdout and exit")
    tui.add_argument("--interval", type=float, default=5.0,
                     help="refresh interval in seconds")
    tui.add_argument("--width", type=int, default=120)
    tui.add_argument("--height", type=int, default=40)
    tui.add_argument("--view", choices=["observability", "providers", "sanitize"],
                     default="observability",
                     help="the pane a one-shot frame renders")
    tui.add_argument("--fullscreen", action="store_true",
                     help="start in fullscreen focus layout")
    tui.add_argument("--attention", action="store_true",
                     help="opt in to terminal attention cues")
    tui.add_argument("--strategy-task-dir", default=None, metavar="DIR",
                     help="show the read-only Strategy/Publication Co-Lead panel")
    tui.add_argument("--strategy-task-id", default=None, metavar="ID",
                     help="show the Strategy/Publication Co-Lead panel for a task id")

    serve = sub.add_parser("serve", help="Run the local service")
    serve.add_argument("--workspace", metavar="PATH", default=argparse.SUPPRESS,
                       help="One-shot design workspace path (not persisted)")
    serve.add_argument("--host", default=None,
                       help="bind host (default: $ADVERGE_HOST or localhost)")
    serve.add_argument("--port", type=int, default=None,
                       help="bind port (default: $ADVERGE_PORT or 8765)")
    serve.add_argument("--allow-remote-bind", action="store_true",
                       help="allow a non-loopback --host; accepts the exposure risk")
    serve.add_argument("--reload", action="store_true")

    doctor = sub.add_parser("doctor", help="Check the build against the spec")
    doctor.add_argument("--modes", action="store_true")
    doctor.add_argument("--check-config", action="store_true")
    doctor.add_argument("--tools", action="store_true")
    doctor.add_argument("--invariants", action="store_true")
    doctor.add_argument("--all", action="store_true")

    modes = sub.add_parser("modes", help="Per-mode agent pools")
    _add_json(modes)

    mode_pool = sub.add_parser("mode-pool", help="Set one mode's agent pool")
    mode_pool.add_argument("mode")
    mode_pool.add_argument("--agents", default="",
                           help="comma-separated agent ids; empty means the whole roster")
    mode_pool.add_argument("--min-agents", type=int, default=None)
    _add_json(mode_pool)

    p_adv = sub.add_parser(
        "adversarial",
        help="Adversarial code review against spec/AGENTS contracts")
    p_adv.add_argument("adversarial_args", nargs=argparse.REMAINDER,
                       help="review arguments; also --install-skill")

    p_lit = sub.add_parser(
        "literature",
        help="Citation audit and schema-first dataset curation with provenance")
    p_lit.add_argument("literature_args", nargs=argparse.REMAINDER,
                       help="check | curate | validate | list | show | status, then its arguments")

    research = sub.add_parser("research", help="Measured research signals")
    research_sub = research.add_subparsers(dest="research_command", required=True)
    research_status = research_sub.add_parser("status", help="Research snapshot")
    research_status.add_argument("task_id", nargs="?")
    _add_json(research_status)
    research_eval = research_sub.add_parser("eval", help="Eval configuration/report")
    research_eval.add_argument("task_id", nargs="?")
    _add_json(research_eval)
    research_replay = research_sub.add_parser("replay", help="Replay provenance hashes")
    research_replay.add_argument("task_id")
    _add_json(research_replay)
    research_cascade = research_sub.add_parser(
        "cascade", help="Run the local stage over supplied evidence")
    research_cascade.add_argument("task_id")
    research_cascade.add_argument("query")
    research_cascade.add_argument("--evidence", default="",
                                  help="JSON file: a list of source records")
    research_cascade.add_argument("--identifier", action="append", default=[],
                                  help="identifier to resolve (repeatable)")
    research_cascade.add_argument("--resume", action="store_true",
                                  help="retry a halted session")
    _add_json(research_cascade)
    research_verify = research_sub.add_parser(
        "verify", help="Verify claims against the saved session registry")
    research_verify.add_argument("task_id")
    research_verify.add_argument("--claims", required=True,
                                 help="JSON file: a list of claim objects")
    research_verify.add_argument("--proposer", default="proposer")
    research_verify.add_argument("--falsifier", default="falsifier")
    research_verify.add_argument("--judge", default="judge")
    _add_json(research_verify)
    research_target = research_sub.add_parser(
        "target", help="Record measured target values for a task")
    research_target.add_argument("task_id")
    research_target.add_argument("--set", action="append", default=[],
                                 metavar="NAME=VALUE",
                                 help="set one measured value (repeatable)")
    _add_json(research_target)
    _add_json(research_sub.add_parser("weights", help="Dump source weights"))
    research_augment = research_sub.add_parser(
        "augment", help="Dump Round-3 priors, or route one failure mode")
    research_augment.add_argument("--failure-mode", default="",
                                  help="route this failure mode instead of dumping the table")
    _add_json(research_augment)
    research_attribution = research_sub.add_parser(
        "attribution", help="Decompose a harness gain into overfit/scaling/transfer")
    research_attribution.add_argument("--baseline", type=float, required=True)
    research_attribution.add_argument("--evolved", type=float, required=True)
    research_attribution.add_argument("--holdout", type=float, required=True)
    research_attribution.add_argument("--control", type=float, default=None)
    research_attribution.add_argument("--compute-ratio", type=float, default=1.0)
    _add_json(research_attribution)

    strategy = sub.add_parser(
        "strategy", help="Strategy/Publication Co-Lead status for a task")
    from adverge.pipeline.strategy_status import add_arguments as add_strategy_arguments
    add_strategy_arguments(strategy)

    sub.add_parser("version", help="Print the version")
    return parser


def _runs_text(data: Any) -> str:
    rows = data.get("tasks", data if isinstance(data, list) else [])
    if not rows:
        return "No runs yet. Submit one with: adverge run \"<task>\""
    return _table(["Run", "Mode", "Status", "Started", "Duration", "Cost"], [
        [row.get("task_id") or row.get("id") or "—",
         row.get("mode") or "—", _status_word(row.get("status")),
         _fmt_time(row.get("started_at") or row.get("created_at")),
         _fmt_duration_ms(row.get("duration_ms")),
         _fmt_money(row.get("cost_usd"))]
        for row in rows], right={4, 5})


def _status_text(data: Any) -> str:
    lines = [
        "Task     %s" % (data.get("task_id") or "—"),
        "Status   %s" % _status_word(data.get("status")),
        "Mode     %s" % (data.get("mode") or "—"),
        "Started  %s" % _fmt_time(data.get("started_at") or data.get("created_at")),
        "Updated  %s" % _fmt_time(data.get("updated_at")),
        "Cost     %s" % _fmt_money(data.get("cost_usd")),
    ]
    tokens = data.get("tokens") or {}
    if tokens:
        lines.append("Tokens   %s in / %s out" % (
            _fmt_num(tokens.get("input")), _fmt_num(tokens.get("output"))))
    verification = data.get("verification")
    if verification:
        lines.append("Verified %s/%s checks passed" % (
            _fmt_num(verification.get("passed")), _fmt_num(verification.get("total"))))
    progress = data.get("progress") or []
    if progress:
        lines.append("")
        lines.append(_table(["Phase", "State"], [
            [row.get("node"), _status_word(row.get("status"))] for row in progress]))
    if data.get("error"):
        lines.append("Error    %s" % data["error"])
    return "\n".join(lines)


def _wait(task_id: str, as_json: bool) -> int:
    """Wait for one queued run and print its terminal status once."""
    terminal = {"completed", "failed", "cancelled", "blocked", "timeout",
                "error", "winner_selected", "interrupted"}
    while True:
        data = api_get("/status/%s" % task_id)
        status = str(data.get("status") or "unknown")
        if status in terminal:
            if as_json:
                print(json.dumps(data, indent=2, sort_keys=True))
            else:
                print(_status_text(data))
            return 0 if status in ("completed", "winner_selected") else 1
        time.sleep(1.0)


def _watch(task_id: str, interval: float, as_json: bool) -> int:
    terminal = {"completed", "failed", "cancelled", "blocked", "timeout",
                "error", "winner_selected", "interrupted"}
    last = None
    while True:
        data = api_get("/status/%s" % task_id)
        status = str(data.get("status") or "unknown")
        if as_json:
            print(json.dumps(data, sort_keys=True))
        elif status != last:
            print("%s  %s  %s" % (_fmt_time(data.get("updated_at")),
                                  _status_word(status),
                                  data.get("mode") or "—"))
            last = status
        if status in terminal:
            if as_json:
                return 0 if status in ("completed", "winner_selected") else 1
            print(_status_text(data))
            return 0 if status in ("completed", "winner_selected") else 1
        time.sleep(max(0.2, float(interval)))


def _providers_text(data: Any) -> str:
    records = data.get("providers") or []
    statuses = data.get("statuses") or {}
    lines = []
    if records:
        rows = [[row.get("id"), row.get("display_name") or "—",
                 row.get("api_protocol") or "—", row.get("key_state") or "—",
                 _fmt_num(row.get("model_count", 0))]
                for row in records]
        lines.append("PROVIDER RECORDS")
        lines.append(_table(["Record", "Display name", "Protocol", "Key", "Models"],
                            rows, right={4}))
    else:
        lines.append("No provider records. Add one with: adverge provider add …")
    if statuses:
        if lines:
            lines.append("")
        rows = []
        for ident, row in sorted(statuses.items()):
            rows.append([ident, row.get("provider_id") or "—",
                         row.get("key_state") or "—",
                         "yes" if row.get("schedulable") else "no",
                         row.get("source") or "—"])
        lines.append("HARNESS ROUTES · agent mode %s · %s/%s routable" % (
            data.get("agent_mode") or "—", data.get("routable", "—"),
            data.get("total", "—")))
        lines.append(_table(["Harness", "Route", "Key", "Schedulable", "Source"], rows))
    return "\n".join(lines)


def _split_ids(value: Any) -> list:
    """`a, b` -> `["a", "b"]`; `""` -> `[]`, which clears the subset."""
    return [part.strip() for part in str(value or "").split(",") if part.strip()]


def _selection_text(data: Any) -> str:
    models = data.get("models") or []
    lines = ["%s · %d saved model(s) · default %s (%s)" % (
        data.get("provider") or "—", len(models),
        data.get("default_model") or "—", data.get("default_status") or "—")]
    for label in ("curated", "free"):
        rows = [[label, model] for model in (data.get(label) or [])]
        if rows:
            lines.append(_table(["Set", "Model"], rows))
        else:
            lines.append("%s: none" % label)
    return "\n".join(lines)


def _prune(args: argparse.Namespace) -> int:
    """Delete a run's remains, with the run page's own data kept intact.

    A dry run is the default and prints exactly what --yes would remove: the
    plan and the deletion come from one function, so they cannot disagree.
    Refuses while any run is live, because a run writes into its own directory
    as it goes.
    """
    from adverge.subsystems import retention
    from adverge.state_paths import tasks_dir as resolve_tasks_dir

    root = Path(__file__).resolve().parents[1]
    tasks_dir = resolve_tasks_dir(root / "tasks")

    try:
        runs = api_get("/runs")
    except Exception:
        runs = {}
    live = [r for r in (runs.get("runs") or []) if isinstance(r, dict) and r.get("live")]
    if live:
        print("Refusing: %d run(s) are live, and a run writes into its own directory "
              "while it goes. Stop them first." % len(live))
        return 2

    states = [s.strip() for s in (args.state or "").split(",") if s.strip()]
    targets = retention.scan(tasks_dir, older_than_days=args.older_than,
                             states=states or None, keep=max(0, args.keep))
    result = retention.prune(targets, include_provenance=args.include_provenance,
                             tasks_dir=tasks_dir, reason=args.reason,
                             apply=bool(args.yes))
    if _json_out(args, result):
        return 0

    if not result["runs"]:
        print("Nothing to prune under %s with those filters." % tasks_dir)
        return 0
    print("%s: %d run(s) — %s" % ("Removed" if args.yes else "Would remove",
                                  result["runs"],
                                  ", ".join("%s %d" % (k, v)
                                            for k, v in sorted(result["states"].items()))))
    print("  derived     %d file(s), %.1f KB" % (result["derived_files"],
                                                 result["derived_bytes"] / 1024.0))
    if args.include_provenance:
        print("  provenance  %d file(s), %.1f KB  <- the run's own record"
              % (result["provenance_files"], result["provenance_bytes"] / 1024.0))
    else:
        print("  provenance  kept (--include-provenance forgets the run)")
    for task_id in result["task_ids"][:10]:
        print("  - %s" % task_id)
    if len(result["task_ids"]) > 10:
        print("  … and %d more" % (len(result["task_ids"]) - 10))
    if not args.yes:
        print("\nNothing was deleted. Re-run with --yes to apply.")
    return 0


def _preflight_text(data: Any) -> str:
    checks = data.get("checks") or []
    if not checks:
        return "No preflight checks were returned."
    return _table(["Check", "Scope", "Result", "Reason"], [
        [row.get("check"), row.get("scope"), _status_word(row.get("result")),
         row.get("reason") or "—"] for row in checks])


def _storage_text(data: Any) -> str:
    rows = [
        ["Tasks", data.get("tasks", {}).get("bytes", "—"),
         data.get("tasks", {}).get("files", "—")],
        ["Sources", data.get("sources", {}).get("bytes", "—"),
         data.get("sources", {}).get("files", "—")],
        ["Ledger", data.get("ledger", {}).get("bytes", "—"),
         data.get("ledger", {}).get("files", "—")],
        ["Total", data.get("total_bytes", "—"), "—"],
    ]
    text = _table(["Area", "Bytes", "Files"], [
        [row[0], _fmt_num(row[1]) if isinstance(row[1], int) else "—",
         _fmt_num(row[2]) if isinstance(row[2], int) else "—"]
        for row in rows], right={1, 2})
    disk = data.get("disk") or {}
    if disk.get("used_percent") is not None:
        text += "\nDisk %s%% used (%s free)" % (
            disk.get("used_percent"),
            _fmt_num(round(disk.get("free_bytes", 0) / (1024 ** 3))) + " GB")
    return text


def _sanitize_payload(data: Any) -> dict:
    """The contract shape, whether the route already sends it or sends the
    report's own counts. ``applied`` is always null: this build has no apply."""
    payload = data if isinstance(data, dict) else {}
    counts = payload.get("counts") or {}
    groups = payload.get("groups") or []
    dropped = counts.get("dropped")
    if dropped is None:
        dropped = sum(len(group.get("drop") or ()) for group in groups
                      if isinstance(group, dict))
    return {
        "ok": True,
        "policy": payload.get("policy") or "keep_newest",
        "counts": {
            "items": int(counts.get("items", counts.get("objects", 0)) or 0),
            "groups": int(counts.get("groups", len(groups)) or 0),
            "relations": int(counts.get("relations", 0) or 0),
            "dropped": int(dropped or 0),
        },
        "reclaimable": int(payload.get("reclaimable") or 0),
        "groups": groups,
        "applied": None,
    }


def _sanitize_text(data: dict) -> str:
    counts = data.get("counts") or {}
    policy = data.get("policy") or "—"
    lines = ["SANITATION CHECK · policy %s" % policy]
    if not counts.get("items"):
        lines.append("The corpus is empty: no task inputs have been saved yet.")
        lines.append("Nothing was deleted: this scan is read-only.")
        return "\n".join(lines)
    lines.append("")
    lines.append(_table(
        ["Items", "Groups", "Relations", "Dropped", "Reclaimable"],
        [[_fmt_num(counts.get("items")), _fmt_num(counts.get("groups")),
          _fmt_num(counts.get("relations")), _fmt_num(counts.get("dropped")),
          _fmt_bytes(data.get("reclaimable"))]], right={0, 1, 2, 3, 4}))
    groups = data.get("groups") or []
    if groups:
        lines.append("")
    shown = 0
    for group in groups:
        if not isinstance(group, dict):
            continue
        shown += 1
        lines.append("GROUP %d · %s · task %s · reclaimable %s" % (
            shown, group.get("group") or "—", group.get("task") or "—",
            _fmt_bytes(group.get("reclaimable"))))
        for ident in (group.get("keep") or [])[:3]:
            lines.append("  keep    %s" % ident)
        for row in (group.get("drop") or [])[:10]:
            if isinstance(row, dict):
                lines.append("  drop    %s (%s)" % (
                    row.get("id"), _fmt_bytes(row.get("bytes"))))
        if not group.get("drop"):
            for ident in (group.get("notify") or [])[:10]:
                lines.append("  flag    %s" % ident)
    if not shown:
        lines.append("No duplicate groups: every saved input is distinct.")
    lines.append("")
    lines.append("Nothing was deleted: scan only. Task inputs have no trash, and "
                 "deleting a task is its retention. There is no --apply.")
    return "\n".join(lines)


def _sanitize(args: argparse.Namespace) -> int:
    """Read-only whole-corpus sanitation check, then what the policy would drop.

    There is no apply in this repository: a task input has no trash, so a
    deletion could not be undone, and deleting a task is its own retention.
    ``--apply`` is refused instead of silently ignored.
    """
    if args.apply:
        print("Refused: a sanitation check never deletes a task input, and task "
              "inputs have no trash. Deleting a task is its retention. Re-run "
              "without --apply to scan; nothing was deleted.")
        return 2
    data = api_get("/system/sanitize?policy=" + args.policy)
    payload = _sanitize_payload(data)
    if _json_out(args, payload):
        return 0
    print(_sanitize_text(payload))
    return 0


def _cost_text(data: Any) -> str:
    tokens = data.get("tokens") or {}
    budget = (data.get("budget") or {}).get("usd")
    lines = [
        "Window   %s" % (data.get("window") or "all"),
        "Spend    %s" % _fmt_money(data.get("total_usd")),
        "Runs     %s" % _fmt_num(data.get("runs")),
        "Tokens   %s total (%s in / %s out)" % (
            _fmt_num(tokens.get("total")), _fmt_num(tokens.get("input")),
            _fmt_num(tokens.get("output"))),
        "Budget   %s" % _fmt_money(budget),
    ]
    modes = data.get("modes") or []
    if modes:
        lines.append("")
        lines.append(_table(["Mode", "Runs", "Tokens", "Spend"], [
            [row.get("mode"), _fmt_num(row.get("runs")),
             _fmt_num(row.get("total_tokens")), _fmt_money(row.get("cost_usd"))]
            for row in modes], right={1, 2, 3}))
    return "\n".join(lines)


def _observability_text(data: Any) -> str:
    """The same dense projection the Overview board renders.

    Three facts first (runs, events, artefacts), then the flow, the event
    density, the jobs, the ledger, the checks, and the written files. It is a
    terminal view, not a second computation: every number came from
    ``/observability``.
    """
    totals = data.get("totals") or {}
    lines = [
        "Runs %s  Events %s  Failed %s  Interrupted %s  Artefacts %s  Phases %s" % (
            _fmt_num(totals.get("runs")), _fmt_num(totals.get("events")),
            _fmt_num(totals.get("failed")), _fmt_num(totals.get("interrupted")),
            _fmt_num(totals.get("artefacts")), _fmt_num(totals.get("phases"))),
        "Window %sm · %sm buckets · artefact bytes %s" % (
            data.get("window_minutes") or "—", data.get("bucket_minutes") or "—",
            _fmt_num(totals.get("artefact_bytes"))),
    ]

    flow = data.get("flow") or []
    if flow:
        lines.append("")
        lines.append(_table(["Stage", "Done", "Total", "Tone"], [
            [row.get("label") or row.get("key"), _fmt_num(row.get("completed")),
             _fmt_num(row.get("total")), row.get("tone") or "—"]
            for row in flow], right={1, 2}))

    buckets = data.get("buckets") or []
    if buckets:
        peak = max([int(row.get("total") or 0) for row in buckets] or [0])
        scale = " ▁▂▃▄▅▆▇█"
        spark = "".join(
            scale[min(len(scale) - 1, int((int(row.get("total") or 0) / peak) *
                                          (len(scale) - 1)))]
            if peak else " " for row in buckets)
        lines.append("")
        lines.append("Event density  %s  (peak %s)" % (spark, _fmt_num(peak)))

    jobs = (data.get("jobs") or [])[:12]
    if jobs:
        lines.append("")
        lines.append(_table(["Run", "Mode", "Status", "Phases", "Duration", "Cost"], [
            [str(row.get("task_id") or "—")[:12], row.get("mode") or "—",
             _status_word(row.get("status")),
             "%s/%s" % (_fmt_num(row.get("completed")), _fmt_num(row.get("phases"))),
             _fmt_duration_ms(row.get("duration_ms")),
             _fmt_money(row.get("cost_usd"))]
            for row in jobs], right={3, 4, 5}))

    events = (data.get("events") or [])[:15]
    if events:
        lines.append("")
        lines.append(_table(["Time", "Severity", "Kind", "Message", "Ref"], [
            [_fmt_time(row.get("at")), row.get("severity") or "—",
             row.get("kind") or "—", str(row.get("message") or "—")[:70],
             row.get("ref") or "—"] for row in events]))

    checks = data.get("checks") or []
    if checks:
        lines.append("")
        lines.append(_table(["Mark", "Check", "Detail"], [
            [row.get("mark") or "—", row.get("label") or "—",
             row.get("meta") or "—"] for row in checks]))

    artefacts = (data.get("artefacts") or [])[:10]
    if artefacts:
        lines.append("")
        lines.append(_table(["Path", "Kind", "Bytes", "Written", "Run"], [
            [str(row.get("path") or "—")[:60], row.get("kind") or "—",
             _fmt_num(row.get("bytes")), _fmt_time(row.get("added_at")),
             str(row.get("task_id") or "—")[:8]] for row in artefacts],
            right={2}))
    return "\n".join(lines)


def _quality_text(view: str, data: Any) -> str:
    if view == "summary":
        return "\n".join([
            "Verifications %s" % _fmt_num(data.get("verifications")),
            "Failed        %s" % _fmt_num(data.get("failed")),
        ])
    if view == "trend":
        summary = data.get("summary") or {}
        lines = [
            "Runs      %s" % _fmt_num(summary.get("runs")),
            "Checks    %s" % _fmt_num(summary.get("checks")),
            "Pass rate %s" % (
                "—" if summary.get("rate") is None
                else "%.1f%%" % (summary["rate"] * 100)),
        ]
        series = data.get("series") or []
        if series:
            lines.append("")
            lines.append(_table(["Date", "Run", "Passed", "Checks", "Rate"], [
                [row.get("date") or "—", row.get("task_id") or "—",
                 _fmt_num(row.get("passed")), _fmt_num(row.get("total")),
                 "%.0f%%" % (row.get("rate", 0) * 100)]
                for row in series], right={2, 3, 4}))
        return "\n".join(lines)
    rows = data.get("items") or data.get(view) or data.get("checks") or data.get("invariants") or []
    if not rows:
        return "No %s data has been recorded." % view.replace("-", " ")
    return _table(["ID", "Status", "Detail"], [
        [row.get("id") or row.get("invariant_id") or row.get("check_id") or "—",
         _status_word(row.get("status") or row.get("result")),
         row.get("detail") or row.get("reason") or row.get("statement") or "—"]
        for row in rows])


def _review_text(data: Any) -> str:
    lines = ["Item     %s" % (data.get("ref") or data.get("id") or "—"),
             "Agent    %s" % (data.get("agent") or "—"),
             "Status   %s" % _status_word(data.get("status", "pending"))]
    if data.get("risk"):
        lines.append("Risk     %s" % data["risk"])
    if data.get("diff") or data.get("content"):
        lines.append("")
        lines.append(str(data.get("diff") or data.get("content"))[:4000])
    return "\n".join(lines)


def _research_text(data: Any) -> str:
    budget = data.get("budget") or {}
    lines = [
        "Task      %s" % (data.get("task_id") or "—"),
        "Observed  %s" % ("yes" if data.get("observed") else "no"),
        "Phase     %s" % (data.get("phase") or "—"),
        "Tier      %s" % (data.get("stage") or "none"),
        "Records   %s" % _fmt_num(data.get("records")),
        "Spend     %s / %s" % (_fmt_money(budget.get("spent_usd")),
                               _fmt_money(budget.get("envelope_usd"))),
        "Calls     %s" % _fmt_num(budget.get("calls")),
    ]
    targets = data.get("targets") or []
    for row in targets:
        if not row.get("enabled"):
            lines.append("Target    disabled")
        else:
            met = row.get("met")
            word = "—" if met is None else ("met" if met else "not met")
            lines.append("Target    %s=%s / %s (%s)" % (
                row.get("name"), _fmt_num(row.get("current")),
                _fmt_num(row.get("value")), word))
    magero = data.get("magero") or {}
    if magero:
        lines.append("Magero    %s · %s since rotate%s" % (
            magero.get("phase") or "—",
            _fmt_num(magero.get("sessions_since_rotate")),
            " · degraded" if magero.get("degraded") else ""))
    blind = data.get("blind_spots") or {}
    lines.append("Atlas     %s regions" % _fmt_num(blind.get("count")))
    observatory = data.get("observatory") or {}
    lines.append("Patterns  %s" % _fmt_num(observatory.get("patterns")))
    evaluation = data.get("eval") or {}
    lines.append("Eval      %s" % (evaluation.get("status") or "—"))
    if data.get("note"):
        lines.append("Note      %s" % data["note"])
    return "\n".join(lines)


def _research_eval_text(data: Any) -> str:
    report = data.get("report") or {}
    lines = [
        "Eval      %s" % (data.get("status") or "—"),
        "Enabled   %s" % ("yes" if data.get("enabled") else "no"),
        "Rows      %s" % _fmt_num(data.get("rows")),
        "Usable    %s" % _fmt_num(report.get("usable_rows")),
        "CI method %s" % (data.get("ci_method") or "binomial standard error"),
    ]
    per_slice = report.get("per_slice") or {}
    if report.get("incomplete"):
        lines.append("Report    incomplete — no usable answer key")
    elif not per_slice:
        lines.append("Report    none recorded")
    else:
        rows = []
        for name in sorted(per_slice):
            row = per_slice[name] or {}
            rows.append([
                name,
                _fmt_num(row.get("n")),
                _fmt_num(row.get("hits")),
                "—" if row.get("recall") is None else "%.3f" % row["recall"],
                row.get("recall_with_ci") or ("point only" if row.get("point_only") else "—"),
            ])
        lines.append("")
        lines.append(_table(["Slice", "N", "Hits", "Recall", "95% CI"], rows, right={1, 2, 3}))
    if data.get("error"):
        lines.append("Error     %s" % data["error"])
    return "\n".join(lines)


def _load_json_file(path: str) -> Any:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except OSError as exc:
        raise SystemExit("ERROR: cannot read %s: %s" % (path, exc))
    except ValueError as exc:
        raise SystemExit("ERROR: %s is not valid JSON: %s" % (path, exc))


def _research_cascade_text(payload: Any) -> str:
    cascade = payload.get("cascade") or {}
    lines = [
        "Task      %s" % (payload.get("task_id") or "—"),
        "Stage     %s" % (cascade.get("stage") or "—"),
        "Records   %s" % _fmt_num(len(payload.get("selected") or [])),
        "Partial   %s" % ("yes" if cascade.get("partial") else "no"),
        "Searched  %s" % (", ".join(cascade.get("searched") or []) or "—"),
    ]
    if cascade.get("reason"):
        lines.append("Reason    %s" % cascade["reason"])
    for record_id in (payload.get("selected") or [])[:20]:
        lines.append("Selected  %s" % record_id)
    truncated = sum(1 for row in (payload.get("excerpts") or [])
                    if row.get("truncated"))
    metadata_only = sum(1 for row in (payload.get("excerpts") or [])
                        if row.get("metadata_only"))
    if truncated or metadata_only:
        lines.append("Excerpts  %s truncated · %s metadata-only"
                     % (_fmt_num(truncated), _fmt_num(metadata_only)))
    return "\n".join(lines)


def _research_verify_text(payload: Any) -> str:
    lines = [
        "Task      %s" % (payload.get("task_id") or "—"),
        "Survived  %s" % _fmt_num(payload.get("survived")),
        "Refuted   %s" % _fmt_num(payload.get("refuted")),
    ]
    for row in payload.get("claims") or []:
        lines.append("%-9s %-10s %s" % (
            row.get("verdict", "—"), row.get("citation") or "—",
            (row.get("claim") or "")[:70]))
        if row.get("unverified_reason"):
            lines.append("          %s" % row["unverified_reason"])
    return "\n".join(lines)


def _research_augment_text(payload: Any) -> str:
    decision = payload.get("decision")
    if not decision:
        rows = []
        for key, priors in sorted(payload["round3_augment"].items()):
            rows.append([key, ", ".join(priors) if priors else "—"])
        return _table(["Failure mode", "Priors"], rows)
    return "\n".join([
        "Mode      %s" % decision.get("failure_mode", "—"),
        "Sources   %s" % (", ".join(decision.get("chosen_sources") or []) or "—"),
        "Priors    %s" % (", ".join(decision.get("priors") or []) or "—"),
        "Gain      %.3f" % float(decision.get("expected_gain") or 0.0),
    ])


def _research_attribution_text(payload: Any) -> str:
    if payload.get("status") == "disabled":
        return "Attribution disabled in configuration."
    shares = payload.get("shares") or {}
    delta = payload.get("delta") or {}
    return "\n".join([
        "Observed  %.3f" % float(payload.get("observed_gain") or 0.0),
        "Transfer  %.3f (%.0f%%)" % (delta.get("generalizable", 0.0),
                                     shares.get("generalizable", 0.0) * 100),
        "Overfit   %.3f (%.0f%%)" % (delta.get("overfit", 0.0),
                                     shares.get("overfit", 0.0) * 100),
        "Scaling   %.3f (%.0f%%)" % (delta.get("test_time_scaling", 0.0),
                                     shares.get("test_time_scaling", 0.0) * 100),
        "Control   %s" % ("missing" if payload.get("control_missing") else "present"),
        "Verdict   %s" % ("significant" if payload.get("significant") else "not significant"),
    ])


def _research(args: argparse.Namespace) -> int:
    command = args.research_command
    if command == "weights":
        from adverge.retrieval.augment import BASE_WEIGHTS
        payload = {"weights": BASE_WEIGHTS}
    elif command == "augment":
        from adverge.retrieval.augment import ROUND3_AUGMENT, route
        mode = getattr(args, "failure_mode", "")
        if mode:
            try:
                decision = route({}, mode)
            except Exception as exc:  # fail closed, named
                raise SystemExit("ERROR: %s" % exc)
            payload = {"decision": decision.__dict__}
        else:
            payload = {"round3_augment": ROUND3_AUGMENT}
    elif command == "attribution":
        from pathlib import Path
        from adverge.subsystems.harness_delta_attribution import (
            HarnessDeltaAttribution)
        attribution = HarnessDeltaAttribution({"enabled": True}, Path("."))
        payload = attribution.decompose(
            args.baseline, args.evolved, args.holdout,
            compute_ratio=args.compute_ratio, control_score=args.control)
    elif command == "cascade":
        evidence = _load_json_file(args.evidence) if args.evidence else []
        if isinstance(evidence, dict):
            evidence = evidence.get("records") or []
        if not args.evidence and not args.resume:
            raise SystemExit("ERROR: --evidence is required unless --resume is set")
        payload = api_post("/research/cascade", {
            "task_id": args.task_id, "query": args.query,
            "evidence": evidence,
            "identifiers": list(args.identifier or []),
            "resume": bool(args.resume),
        })
    elif command == "verify":
        payload = api_post("/research/verify", {
            "task_id": args.task_id,
            "claims": _load_json_file(args.claims),
            "proposer_agent": args.proposer,
            "falsifier_agent": args.falsifier,
            "judge_agent": args.judge,
        })
    elif command == "target":
        values = {}
        for item in args.set or []:
            if "=" not in item:
                raise SystemExit("ERROR: --set expects NAME=VALUE, got %r" % item)
            name, raw = item.split("=", 1)
            try:
                values[name] = float(raw)
            except ValueError:
                raise SystemExit("ERROR: --set %s is not a number" % name)
        payload = api_post("/research/targets", {
            "task_id": args.task_id, "values": values})
    elif command == "replay":
        payload = api_get("/research/replay?task_id=%s" % args.task_id)
    elif command == "eval":
        suffix = "?task_id=%s" % args.task_id if args.task_id else ""
        payload = api_get("/research/eval" + suffix)
    else:
        suffix = "?task_id=%s" % args.task_id if args.task_id else ""
        payload = api_get("/research/status" + suffix)
    if getattr(args, "json", False):
        print(json.dumps(payload, indent=2, sort_keys=True))
    elif command == "weights":
        print(_table(["Source", "Weight"],
                     [[key, "%.2f" % value] for key, value in payload["weights"].items()],
                     right={1}))
    elif command == "augment":
        print(_research_augment_text(payload))
    elif command == "attribution":
        print(_research_attribution_text(payload))
    elif command == "cascade":
        print(_research_cascade_text(payload))
    elif command == "verify":
        print(_research_verify_text(payload))
    elif command == "target":
        for row in payload.get("targets") or []:
            if not row.get("enabled"):
                print("Target    disabled")
                continue
            met = row.get("met")
            print("Target    %s=%s / %s (%s)" % (
                row.get("name"), _fmt_num(row.get("current")),
                _fmt_num(row.get("value")),
                "—" if met is None else ("met" if met else "not met")))
    elif command == "replay":
        count = payload.get("rows")
        print("Task %s · %s %s · %s" % (
            payload.get("task_id"), _fmt_num(count),
            "row" if count == 1 else "rows",
            "ok" if payload.get("ok") else "MISMATCH"))
        return 0 if payload.get("ok") else 1
    elif command == "eval":
        print(_research_eval_text(payload))
    else:
        print(_research_text(payload))
    return 0


def _run_sequential(text: str, session: dict, *, json_out: bool = False) -> int:
    """Execute a chain in-process and map its status to the CLI exit code.

    `run --mode swarm_sequential` is local on purpose: the chain creates
    worktrees and branches in the operator's repository and needs the same
    working tree the operator invoked the CLI from. The service queue path still
    dispatches the same `adverge.runner.chain.run` through the orchestrator, so
    both entry points share one implementation (PART 379).
    """
    import uuid
    from datetime import datetime, timezone

    from adverge.config_loader import load_global_config
    from adverge.runner import chain
    from adverge.subsystems.cost_tracker import CostTracker

    try:
        config = load_global_config()
    except Exception as exc:  # noqa: BLE001 - an unreadable config is a refusal
        print("Refused: E_SEQ_BAD_CONFIG: cannot load config: %s" % exc)
        return 2
    try:
        toplevel = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], capture_output=True,
            text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as exc:
        print("Refused: E_SEQ_BAD_CONFIG: cannot inspect the git work tree: %s"
              % exc)
        return 2
    if toplevel.returncode != 0 or not toplevel.stdout.strip():
        repo_root = Path.cwd()
    else:
        repo_root = Path(toplevel.stdout.strip())
    task_id = "seq-%s-%s" % (
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
        uuid.uuid4().hex[:6])
    # `repo_root` is the git toplevel and is right for git. Run state belongs
    # beside the suite (AGENTS.md rule d): in the four-root checkout that is
    # `development/code/tasks`, and a plain repo (the tests' temporary one) keeps
    # `tasks/` at its own root. The chain refuses a task dir that is not ignored,
    # so both layouts must be representable.
    from adverge.state_paths import tasks_dir as resolve_tasks_dir

    nested = repo_root / "development" / "code"
    tasks_root = resolve_tasks_dir((nested if nested.is_dir() else repo_root) / "tasks")
    task_dir = tasks_root / task_id
    task_dir.mkdir(parents=True, exist_ok=True)
    (task_dir / "task.md").write_text(text or "", encoding="utf-8")
    payload_session = dict(session)
    payload_session["mode"] = "swarm_sequential"
    (task_dir / "session_config.json").write_text(
        json.dumps(payload_session, indent=2, sort_keys=True), encoding="utf-8")
    cap = float((config.get("meta") or {}).get("max_cost_per_run", 3.00))
    tracker = CostTracker(task_id, task_dir, cap_usd=cap)
    result = chain.run(
        task_id, text, config=config, session_config=payload_session,
        cost_tracker=tracker, repo_root=repo_root, task_dir=task_dir,
        base=tasks_root)
    code = chain.exit_code(result)
    if json_out:
        print(json.dumps(result, indent=2, sort_keys=True, default=str))
        return code
    print("Chain %s: %s%s" % (
        task_id, result.get("status"),
        (" (%s)" % result.get("stop_reason")) if result.get("stop_reason") else ""))
    if result.get("promoted") or result.get("winner"):
        winner = result.get("promoted") or result["winner"]
        print("Winner: step %s · %s · %s" % (
            winner.get("step"), winner.get("agent"),
            str(winner.get("commit") or "")[:12]))
    for step in result.get("steps") or []:
        print("  %s. %s — %s / %s / %s" % (
            step.get("n"), step.get("harness") or step.get("agent"),
            step.get("decision") or "?", step.get("lift") or "?",
            str(step.get("commit") or "—")[:12]))
    if result.get("error"):
        error = result["error"]
        if isinstance(error, dict):
            print("Error: %s: %s" % (error.get("code") or "—",
                                     error.get("message") or error))
        else:
            print("Error: %s" % error)
    if code == 0 and (result.get("promoted") or result.get("winner")):
        print("Apply with: adverge apply %s" % task_id)
    else:
        print("Records: %s" % (result.get("task_dir") or task_dir))
    return code


def main(argv: Optional[list[str]] = None) -> int:
    # PART 481: keys are read from outside the checkout, once, before any command
    # needs one. A file that is absent is not an error — the environment may
    # already carry the keys (a shell export, a systemd EnvironmentFile).
    global _CLI_WORKSPACE
    _CLI_WORKSPACE = None
    from adverge.security import secrets_store
    secrets_store.load_env_file()
    parser = build_parser()
    raw_args = list(sys.argv[1:] if argv is None else argv)
    raw_args, inline_workspace = _split_workspace_arg(raw_args)
    if raw_args and raw_args[0] == "adversarial":
        return _adversarial(argparse.Namespace(adversarial_args=raw_args[1:]))
    args = parser.parse_args(raw_args)
    if inline_workspace is not None:
        args.workspace = inline_workspace
    workspace_path = None
    if getattr(args, "workspace", None) is not None:
        from adverge import workspace as workspace_module
        try:
            workspace_path = workspace_module.validate_workspace_path(
                args.workspace)
        except workspace_module.WorkspaceError as exc:
            print("ERROR: %s" % exc, file=sys.stderr)
            return 2
        _CLI_WORKSPACE = str(workspace_path)

    if args.command == "version":
        print("PeerForge Adverge v%s" % VERSION)
        return 0
    if args.command == "strategy":
        from adverge.pipeline.strategy_status import from_namespace
        return from_namespace(args)
    if args.command == "research":
        return _research(args)
    if args.command == "literature":
        return _literature(args)
    if args.command == "adversarial":
        return _adversarial(args)
    if args.command == "tui":
        from adverge.tui import main as tui_main
        argv = ["--interval", str(args.interval),
                "--width", str(args.width), "--height", str(args.height),
                "--view", args.view]
        if args.once:
            argv.append("--once")
        if getattr(args, "fullscreen", False):
            argv.append("--fullscreen")
        if getattr(args, "attention", False):
            argv.append("--attention")
        if getattr(args, "strategy_task_dir", None):
            argv.extend(["--strategy-task-dir", str(args.strategy_task_dir)])
        if getattr(args, "strategy_task_id", None):
            argv.extend(["--strategy-task-id", str(args.strategy_task_id)])
        previous_workspace = os.environ.get("ADVERGE_WORKSPACE")
        if workspace_path is not None:
            os.environ["ADVERGE_WORKSPACE"] = str(workspace_path)
        try:
            return tui_main(argv)
        finally:
            if workspace_path is not None:
                if previous_workspace is None:
                    os.environ.pop("ADVERGE_WORKSPACE", None)
                else:
                    os.environ["ADVERGE_WORKSPACE"] = previous_workspace
    if args.command == "serve":
        return _serve(args.host, args.port, args.reload,
                      getattr(args, "allow_remote_bind", False),
                      workspace=workspace_path)
    if args.command == "doctor":
        from adverge.doctor import main as doctor_main
        flags = []
        for flag in ("--modes", "--check-config", "--tools", "--invariants",
                     "--all"):
            if getattr(args, flag[2:].replace("-", "_"), False):
                flags.append(flag)
        return doctor_main(flags or ["--all"])

    if args.command == "modes":
        from adverge.pool_cli import run_modes
        return run_modes(json_out=getattr(args, "json", False))

    if args.command == "mode-pool":
        from adverge.pool_cli import run_mode_pool
        return run_mode_pool(args.mode, args.agents, args.min_agents,
                             json_out=getattr(args, "json", False))

    if args.command == "run":
        text = args.task or args.description
        if not text:
            print("error: a task description is required: pass it positionally "
                  "or with --task (use --task when --sequence is present, because "
                  "--sequence consumes positional arguments)", file=sys.stderr)
            return 2
        candidate = Path(text)
        if candidate.exists() and candidate.is_file():
            text = candidate.read_text(encoding="utf-8")
        # ``--capability`` is the honest entry point for Batch/RSI/System. It
        # names the legacy mode id only to reach the runner that implements the
        # behaviour today; the session records the capability, not an AC choice.
        capability = getattr(args, "capability", None)
        if capability:
            args.mode = capabilities_layer.legacy_mode_for(capability)
        sequence: list[str] = []
        sequence_bad = ""
        for raw in (getattr(args, "sequence", None) or []):
            for part in str(raw).split(","):
                token = part.strip()
                if not token:
                    sequence_bad = ("--sequence contains an empty token; pass "
                                    "an ordered list of agent ids or harnesses")
                else:
                    sequence.append(token)
        if sequence_bad:
            print("Refused: E_SEQ_BAD_CONFIG: %s" % sequence_bad)
            return 2
        if capability and args.sequence is not None:
            print("Refused: E_SEQ_BAD_CONFIG: --sequence belongs to the AC mode "
                  "swarm_sequential, not to --capability %s" % capability)
            return 2
        if args.sequence is not None and args.mode != "swarm_sequential":
            print("Refused: E_SEQ_BAD_CONFIG: --sequence is only meaningful with "
                  "--mode swarm_sequential (the mode is %r)" % args.mode)
            return 2
        if args.mode == "swarm_sequential" and args.agents:
            print("Refused: E_SEQ_BAD_CONFIG: --agents is not reinterpreted for "
                  "swarm_sequential; pass --sequence instead")
            return 2
        session = {"mode": args.mode}
        if getattr(args, "topology", None):
            session["topology"] = args.topology
        if getattr(args, "ac_utility", None) is not None:
            session["ac_scope"] = {"utility": bool(args.ac_utility)}
        raw_utility_modes = getattr(args, "utility_modes", None) or []
        if raw_utility_modes:
            from adverge import stage_modes as _stage_modes
            pairs = {}
            for item in raw_utility_modes:
                text = str(item)
                if "=" not in text:
                    print("Refused: --utility-mode must be STAGE=MODE, got %r"
                          % text)
                    return 2
                key, value = text.split("=", 1)
                pairs[key.strip()] = value.strip()
            try:
                session["utility_modes"] = _stage_modes.normalize_utility_modes(pairs)
            except ValueError as exc:
                print("Refused: %s" % exc)
                return 2
        if workspace_path is not None:
            session["workspace"] = str(workspace_path)
        if capability:
            session["capability"] = capability
        if args.profile:
            session["profile"] = args.profile
        if args.agents:
            session["agents"] = args.agents
        if args.partial_roles:
            session["roles"] = dict(zip(("generator", "tester", "fixer"),
                                        args.partial_roles))
        if args.main_agent:
            session["main_agent"] = args.main_agent
        if args.sidekick_agent:
            session["sidekick_agent"] = args.sidekick_agent
        if args.decomposer:
            session["decomposer_agent"] = args.decomposer
        if args.inner_mode:
            session["inner_mode"] = args.inner_mode
        if args.outer_mode:
            session["outer_mode"] = args.outer_mode
        if args.mode == "swarm_sequential":
            if sequence:
                session["sequence"] = sequence
            return _run_sequential(text, session,
                                   json_out=getattr(args, "json", False))
        payload = {"task_description": text, "session_config": session}
        if workspace_path is not None:
            payload["workspace"] = str(workspace_path)
        if args.idempotency_key:
            payload["idempotency_key"] = args.idempotency_key
        result = api_post("/run", payload)
        print("Task queued: %s" % result.get("task_id"))
        if getattr(args, "wait", False):
            return _wait(result.get("task_id"), getattr(args, "json", False))
        return 0
    if args.command == "apply":
        from adverge.runner import apply as apply_mod

        keep_branch = True if args.keep_branch else (False if args.delete_branch
                                                     else None)
        try:
            payload = apply_mod.apply(args.task_id, keep_branch=keep_branch)
        except apply_mod.ApplyRefusal as exc:
            if getattr(args, "json", False):
                print(json.dumps(exc.to_payload(), indent=2, sort_keys=True))
            else:
                print("Refused: %s: %s" % (exc.code, exc.detail))
            return 2
        except apply_mod.ApplyError as exc:
            print("Apply failed: %s" % exc)
            return 1
        if getattr(args, "json", False):
            print(json.dumps(payload, indent=2, sort_keys=True))
        else:
            print("Applied %s to %s (fast-forward %s -> %s)%s."
                  % (payload.get("apply_commit", "")[:12],
                     payload.get("operator_branch") or "HEAD",
                     payload.get("apply_previous_head", "")[:12],
                     payload.get("apply_commit", "")[:12],
                     "" if payload.get("kept_branch") else "; branch deleted"))
        return 0
    if args.command == "status":
        data = api_get("/status/%s" % args.task_id)
        if _json_out(args, data):
            return 0
        print(_status_text(data))
        return 0
    if args.command == "watch":
        return _watch(args.task_id, args.interval, args.json)
    if args.command == "stop":
        data = api_post("/stop/%s" % args.task_id)
        if _json_out(args, data):
            return 0
        print("Stopped %s: %s" % (args.task_id, _status_word(data.get("status"))))
        return 0
    if args.command in ("list", "runs"):
        data = api_get("/tasks")
        if _json_out(args, data):
            return 0
        print(_runs_text(data))
        return 0
    if args.command == "session-export":
        data = api_get("/session/%s/export" % args.task_id)
        out = "peerforge_session_%s.json" % args.task_id
        Path(out).write_text(json.dumps(data, indent=2), encoding="utf-8")
        print("Session exported to %s" % out)
        return 0
    if args.command == "review":
        data = api_get("/review/%s" % args.item_id)
        if _json_out(args, data):
            return 0
        print(_review_text(data))
        return 0
    if args.command == "review-queue":
        query = "" if args.status == "all" else "?status=" + args.status
        data = api_get("/review/queue" + query)
        if _json_out(args, data):
            return 0
        rows = data.get("items", [])
        if not rows:
            print("No review items (%s)." % args.status)
            return 0
        print(_table(["Ref", "Agent", "Status", "Risk", "Requested"], [
            [row.get("ref") or row.get("id"), row.get("agent") or "—",
             _status_word(row.get("status", "pending")), row.get("risk") or "—",
             row.get("requested") or row.get("requested_action") or "—"]
            for row in rows]))
        return 0
    if args.command == "review-decide":
        data = api_post("/review/%s/decision" % args.item_id, {
            "action": args.action, "reason": args.reason})
        if _json_out(args, data):
            return 0
        print("Recorded %s for %s (receipt %s)." % (
            args.action, args.item_id, data.get("receipt", "—")))
        return 0
    if args.command == "observability":
        data = api_get("/observability?limit=%d&window_minutes=%d&bucket_minutes=60"
                       % (max(1, int(args.limit)), max(5, int(args.window))))
        if _json_out(args, data):
            return 0
        print(_observability_text(data))
        return 0
    if args.command == "providers":
        status = api_get("/settings/harness-status")
        records = api_get("/settings/providers")
        data = {"providers": records.get("providers", []),
                "catalog": records.get("catalog", []),
                "statuses": status.get("statuses", {}),
                "routable": status.get("routable"),
                "total": status.get("total"),
                "agent_mode": status.get("agent_mode")}
        if _json_out(args, data):
            return 0
        print(_providers_text(data))
        return 0

    if args.command == "provider":
        action = args.provider_command
        if action in ("add", "edit"):
            key_value = ""
            if getattr(args, "api_key_stdin", False):
                key_value = sys.stdin.readline().rstrip("\r\n")
            else:
                key_value = getattr(args, "api_key", "") or ""
            payload: dict = {}
            if action == "add":
                payload = {
                    "id": args.id,
                    "provider": args.provider,
                    "display_name": args.display_name,
                    "base_url": args.base_url,
                    "api_protocol": args.protocol,
                }
                if args.model:
                    payload["models"] = [{"id": value, "name": value}
                                         for value in args.model]
                if args.api_key_env:
                    payload["api_key_env"] = args.api_key_env
                if args.no_key_required:
                    payload["key_required"] = False
            else:
                current = None
                for row in api_get("/settings/providers").get("providers", []):
                    if row.get("id") == args.id:
                        current = row
                        break
                if current is None:
                    raise SystemExit("ERROR: no provider with id %s" % args.id)
                payload = {
                    "id": args.id,
                    "provider": current.get("provider"),
                    "display_name": current.get("display_name"),
                    "base_url": current.get("base_url"),
                    "api_protocol": current.get("api_protocol"),
                    "models": current.get("models") or [],
                    "model": current.get("model") or "",
                    "api_key_env": current.get("api_key_env") or "",
                    "key_required": current.get("key_required", True),
                }
                for field, argument in (("provider", "provider"),
                                        ("display_name", "display_name"),
                                        ("base_url", "base_url"),
                                        ("api_protocol", "protocol"),
                                        ("api_key_env", "api_key_env")):
                    value = getattr(args, argument, None)
                    if value is not None:
                        payload[field] = value
                if args.model is not None:
                    payload["models"] = [{"id": value, "name": value}
                                         for value in args.model]
                    payload["model"] = args.model[0] if args.model else ""
                if args.clear_key:
                    payload["clear_key"] = True
            if key_value:
                payload["api_key"] = key_value
            endpoint = "/settings/providers"
            if action == "edit":
                endpoint += "/" + args.id
                response = api_put(endpoint, payload)
            else:
                response = api_post(endpoint, payload)
            if _json_out(args, response):
                return 0
            row = response.get("provider") or {}
            print("Provider %s saved. Key: %s (%s)." % (
                row.get("id"), row.get("key_state", "—"),
                row.get("key_source", "—")))
            return 0

        if action == "delete":
            endpoint = "/settings/providers/" + args.id
            if args.force:
                endpoint += "?force=1"
            response = api_delete(endpoint)
            if _json_out(args, response):
                return 0
            print("Deleted %s." % args.id)
            if response.get("unbound"):
                print("Unbound: %s" % ", ".join(response["unbound"]))
            return 0

        if action == "key":
            if args.clear:
                response = api_delete("/settings/providers/" + args.id + "/key")
                if _json_out(args, response):
                    return 0
                print("Stored key cleared for %s." % args.id)
                return 0
            key_value = (sys.stdin.readline().rstrip("\r\n")
                         if args.api_key_stdin else args.api_key)
            if not key_value:
                raise SystemExit("ERROR: pass --api-key-stdin or --api-key")
            response = api_put("/settings/providers/" + args.id, {"api_key": key_value})
            if _json_out(args, response):
                return 0
            row = response.get("provider") or {}
            print("Key stored for %s: %s (%s)." % (
                args.id, row.get("key_state", "—"), row.get("key_source", "—")))
            return 0

        if action == "discover":
            payload = {"provider_id": args.id}
            if args.protocol:
                payload["api_protocol"] = args.protocol
            if args.base_url:
                payload["base_url"] = args.base_url
            if not args.id and not args.base_url:
                raise SystemExit("ERROR: pass a record id or --base-url")
            response = api_post("/settings/providers/discover", payload)
            if _json_out(args, response):
                return 0
            rows = [[row.get("id"), row.get("name") or "—",
                     _fmt_num(row.get("context_window")) if row.get("context_window") else "—"]
                    for row in response.get("models", [])]
            print("Fetched %s model(s) from %s" % (
                response.get("count", len(rows)), response.get("url", "—")))
            if rows:
                print(_table(["Model", "Name", "Context"], rows, right={2}))
            if getattr(args, "save", False):
                # The web form keeps a fetched list as a draft until the record is
                # saved; the terminal has no draft, so --save writes it in one step.
                if not args.id:
                    raise SystemExit("ERROR: --save needs a record id "
                                     "(fetch with an id, not --base-url)")
                stored = []
                for row in response.get("models", []):
                    if not row.get("id"):
                        continue
                    entry = {"id": row["id"], "name": row.get("name") or row["id"]}
                    if row.get("context_window"):
                        entry["context_window"] = row["context_window"]
                    stored.append(entry)
                current = next((row for row in
                                api_get("/settings/providers").get("providers", [])
                                if row.get("id") == args.id), None)
                if current is None:
                    raise SystemExit("ERROR: no provider with id %s" % args.id)
                ids = [row["id"] for row in stored]
                wanted = getattr(args, "default_model", "") or str(
                    current.get("model") or "")
                model = wanted if wanted in ids else (ids[0] if ids else "")
                payload = {
                    "id": args.id,
                    "provider": current.get("provider"),
                    "display_name": current.get("display_name"),
                    "base_url": current.get("base_url"),
                    "api_protocol": current.get("api_protocol"),
                    "api_key_env": current.get("api_key_env") or "",
                    "key_required": current.get("key_required", True),
                    "models": stored,
                    "model": model,
                }
                api_put("/settings/providers/" + args.id, payload)
                print("Saved %d model(s) on %s%s." % (
                    len(stored), args.id, (" · default " + model) if model else ""))
            return 0

        if action == "select":
            # The read form prints the subsets; naming either one writes it. The
            # service refuses an id outside the saved list, so the terminal and
            # the console cannot disagree about what a selection may name.
            if args.curated is None and args.free is None:
                data = api_get("/settings/providers/" + args.id + "/selection")
                if _json_out(args, data):
                    return 0
                print(_selection_text(data))
                return 0
            payload = {}
            if args.curated is not None:
                payload["curated"] = _split_ids(args.curated)
            if args.free is not None:
                payload["free"] = _split_ids(args.free)
            response = api_post("/settings/providers/" + args.id + "/selection", payload)
            if _json_out(args, response):
                return 0
            print("%s · curated %d · free %d · default %s." % (
                args.id, len(response.get("curated") or []),
                len(response.get("free") or []), response.get("default_model") or "—"))
            return 0

        if action == "bind":
            response = api_put("/settings/mappings/" + args.harness, {
                "provider_id": args.provider,
                "model_id": args.model,
                "enabled": not args.disable,
            })
            if _json_out(args, response):
                return 0
            print("%s %s %s%s." % (
                args.harness, "bound to" if not args.disable else "disabled on",
                args.provider, ((" · " + args.model) if args.model else "")))
            return 0

        if action == "unbind":
            response = api_delete("/settings/mappings/" + args.harness)
            if _json_out(args, response):
                return 0
            print("%s is back on its configured default." % args.harness)
            return 0
    if args.command == "preflight":
        data = api_get("/preflight")
        if _json_out(args, data):
            return 0
        print(_preflight_text(data))
        return 0
    if args.command == "prune":
        return _prune(args)
    if args.command == "storage":
        data = api_get("/system/storage")
        if _json_out(args, data):
            return 0
        print(_storage_text(data))
        return 0
    if args.command == "sanitize":
        return _sanitize(args)
    if args.command == "cost":
        data = api_get("/cost/summary?window=" + args.window)
        if _json_out(args, data):
            return 0
        print(_cost_text(data))
        return 0
    if args.command == "quality":
        view = args.view
        endpoint = "/quality/" + (
            "summary" if view == "summary" else view)
        data = api_get(endpoint)
        if _json_out(args, data):
            return 0
        print(_quality_text(view, data))
        return 0
    if args.command == "sources":
        params = []
        if args.status:
            params.append("status=" + args.status)
        if args.kind:
            params.append("kind=" + args.kind)
        if args.q:
            params.append("q=" + args.q)
        data = api_get("/sources" + ("?" + "&".join(params) if params else ""))
        if _json_out(args, data):
            return 0
        rows = data.get("items", [])
        if not rows:
            print("No references in the library.")
            return 0
        print(_table(["Name", "Kind", "Status", "Chars", "Added"], [
            [row.get("title") or row.get("name") or row.get("id"),
             row.get("kind") or "—", _status_word(row.get("status")),
             _fmt_num((row.get("extract") or {}).get("chars")),
             _fmt_time(row.get("added_at"))]
            for row in rows]))
        return 0
    if args.command == "budget":
        if args.usd is None:
            data = api_get("/cost/budget")
            if _json_out(args, data):
                return 0
            print("Budget: %s" % _fmt_money(data.get("usd")))
            return 0
        data = api_post("/cost/budget", {"usd": args.usd})
        if _json_out(args, data):
            return 0
        print("Budget set to %s (soft ceiling; warns at 90%%, never auto-stops)."
              % _fmt_money(data.get("usd")))
        return 0
    if args.command == "migrate-memory":
        print(json.dumps(api_post("/migrate-memory", {"dry_run": args.dry_run}), indent=2))
        return 0
    if args.command == "info":
        data = api_get("/info")
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            print("%s v%s\nUsage: %s" % (data.get("service_name"), data.get("version"),
                                         data.get("usage", {}).get("curl", "")))
        return 0
    if args.command == "schema":
        print(json.dumps(api_get("/schema"), indent=2))
        return 0
    if args.command == "capabilities":
        data = api_get("/capabilities")
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            print("Modes: %s" % ", ".join(data.get("modes", [])))
            orchestration = data.get("orchestration") or []
            if orchestration:
                print("Orchestration capabilities (not AC modes):")
                for row in orchestration:
                    state = ("available" if row.get("available") else "unavailable")
                    if row.get("integral"):
                        state += ", integral"
                    print("  %-8s %-24s %s" % (row.get("id"), state,
                                                row.get("entry", "")))
            print("Features: %s" % json.dumps(data.get("features", {})))
        return 0
    if args.command == "rsi-run":
        print(json.dumps(api_post("/rsi/start", {
            "task_description": args.description,
            "inner_mode": args.inner_mode, "outer_mode": args.outer_mode}), indent=2))
        return 0
    if args.command == "release-gate":
        result = api_post("/release-gate", {"benchmark_dir": args.benchmark})
        print("RELEASE VERDICT: %s" % str(result.get("verdict", "unknown")).upper())
        return 0 if result.get("verdict") == "pass" else 1
    if args.command == "benchmark-adversarial":
        result = api_post("/release-gate", {"benchmark_dir": args.benchmark,
                                            "benchmark_type": "adversarial",
                                            "mode": args.mode})
        if not _json_out(args, result):
            print("Adversarial Benchmark Results:")
            print("   Verdict: %s" % _status_word(str(result.get("verdict", "unknown")).upper()))
            details = result.get("details") or {}
            if "cases" in details:
                print("   Cases:   %s" % _fmt_num(details.get("cases")))
        if args.output:
            Path(args.output).write_text(json.dumps(result, indent=2), encoding="utf-8")
            if not args.json:
                print("   Results saved to %s" % args.output)
        return 0 if result.get("verdict") == "pass" else 1
    if args.command == "report":
        data = api_get("/quality/summary")
        if _json_out(args, data):
            return 0
        print(_quality_text("summary", data))
        return 0
    if args.command == "query":
        data = api_get("/quality/summary?limit=%d" % args.limit) if args.failures \
            else api_get("/tasks")
        if _json_out(args, data):
            return 0
        print(_runs_text(data) if not args.failures else _quality_text("summary", data))
        return 0
    parser.error("unknown command")
    return 2


def resolve_bind(host: str | None, port: int | None) -> tuple[str, int]:
    """Resolve the bind address: flag > environment > default."""
    resolved_host = host or os.environ.get("ADVERGE_HOST") or "localhost"
    if port is None:
        raw = os.environ.get("ADVERGE_PORT", "8765")
        try:
            resolved_port = int(raw)
        except ValueError as exc:
            raise SystemExit("ERROR: ADVERGE_PORT is not a number: %r" % raw) from exc
    else:
        resolved_port = int(port)
    if not 1 <= resolved_port <= 65535:
        raise SystemExit("ERROR: port must be between 1 and 65535")
    return resolved_host, resolved_port


_LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}
ALLOW_REMOTE_BIND_ENV = "ADVERGE_ALLOW_REMOTE_BIND"
_TRUTHY = {"1", "true", "yes", "on"}


def remote_bind_allowed(host: str | None, allow_remote_bind: bool = False) -> bool:
    """True when the bind host is loopback or the operator explicitly opted in.

    The console authenticates one local operator and has no per-user accounts,
    so a non-loopback bind publishes every write route to the network. The
    opt-in is a flag or an environment variable set on purpose; a default, a
    typo or a stray ADVERGE_HOST must still be refused.
    """
    clean = (host or "").strip().lower()
    if clean in _LOOPBACK_HOSTS:
        return True
    if allow_remote_bind:
        return True
    return os.environ.get(ALLOW_REMOTE_BIND_ENV, "").strip().lower() in _TRUTHY


def bind_refusal(host: str | None) -> str:
    """The sentence a refused non-loopback bind gets: risk and opt-in named."""
    return (
        "ERROR: refusing to bind %s — this console has no network authentication "
        "in front of it and would expose the local API, task data and provider "
        "keys to anyone who can reach the port. That is the risk of a "
        "non-loopback bind. Pass --allow-remote-bind (or set %s=1) only behind a "
        "trusted reverse proxy or firewall; the default is 127.0.0.1."
        % (host, ALLOW_REMOTE_BIND_ENV))


def _serve(host: str | None, port: int | None, reload: bool,
           allow_remote_bind: bool = False,
           workspace: str | None = None) -> int:
    """Bind host/port: flag > environment > default.

    The environment fallback exists because a systemd unit must be able to move
    the daemon to a free port without editing the command line: several
    PeerForge-derived engines can share a host, and 8765 is the documented
    default for all of them. Moving it off loopback is refused unless
    ``--allow-remote-bind`` or ``ADVERGE_ALLOW_REMOTE_BIND=1`` says so.
    """
    try:
        import uvicorn
    except ImportError:
        print("ERROR: uvicorn is not installed", file=sys.stderr)
        return 2
    try:
        resolved_host, resolved_port = resolve_bind(host, port)
    except SystemExit as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if not remote_bind_allowed(resolved_host, allow_remote_bind):
        print(bind_refusal(resolved_host), file=sys.stderr)
        return 2
    previous_workspace = os.environ.get("ADVERGE_WORKSPACE")
    if workspace:
        os.environ["ADVERGE_WORKSPACE"] = str(workspace)
    try:
        uvicorn.run("gui.backend.main:app", host=resolved_host,
                    port=resolved_port, reload=reload)
    finally:
        if workspace:
            if previous_workspace is None:
                os.environ.pop("ADVERGE_WORKSPACE", None)
            else:
                os.environ["ADVERGE_WORKSPACE"] = previous_workspace
    return 0


if __name__ == "__main__":
    sys.exit(main())