#!/usr/bin/env python3
"""TUI-first launcher for PeerForge Adverge Coding.

Canonical installed names are ``coding`` and ``pf-coding`` (identical wrappers
routing to this module).  The legacy ``peerforge-adverge-coding`` wrapper keeps
its historical serve default and ``--tui`` compatibility.

The launcher owns only process selection and a user-owned loopback service
lifecycle.  It never computes engine facts, never bypasses authentication, and
never prints a secret: the service uses the existing ``adverge.cli serve``
entry point and the TUI/CLI retain bearer, 0600 key-file and loopback session
cookie fallback.
"""
from __future__ import annotations

import contextlib
import fcntl
import ipaddress
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, Iterator, List, Mapping, Optional, Sequence, Tuple

APP_NAME = "peerforge-adverge-coding"
APP_TITLE = "PeerForge Adverge Coding"
SHORT_NAMES = ("coding", "pf-coding")
LEGACY_NAME = "peerforge-adverge-coding"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
READY_TIMEOUT = 25.0
READY_INTERVAL = 0.1
MAX_LOG_BYTES = 1_000_000
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1", "::ffff:127.0.0.1"}
ENV_FILE = "/etc/peerforge-adverge-coding.env"

USAGE = """usage: coding [--tui | --gui | --web | --serve | --doctor]
              [--service URL] [--no-start] [--once] [--help] [--version]
       pf-coding ...   (identical launcher)

Modes:
  (no mode, TTY)   start/reuse the loopback service and launch the Coding TUI
  --tui [ARGS]     explicit TUI (passes TUI arguments such as --once/--width)
  --gui [ARGS]     launch the existing native GUI client
  --web            start/reuse the loopback service and open the web console
  --serve [ARGS]   service/daemon mode (passes arguments to `adverge.cli serve`)
  --service URL    attach to an existing loopback service; never autostart
  --no-start       never autostart; named error when the service is unavailable
  --once           one deterministic TUI snapshot (no curses); no autostart
  --doctor         service health, state/config/auth source, version/build,
                   and loopback/auth notes (never prints a key)
  adversarial ARGS run the packaged adversarial review gate
  --help, -h       show this help
  --version        show the product version

Compatibility: `/usr/bin/peerforge-adverge-coding` keeps its serve default and
`--tui` passthrough; `adverge tui` / `python3 -m adverge.cli tui` are unchanged.
"""


class LauncherError(RuntimeError):
    """A named launcher refusal with a stable exit code."""

    def __init__(self, message: str, exit_code: int = 1):
        super().__init__(message)
        self.exit_code = int(exit_code)


# ------------------------------------------------------------------ helpers


def app_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _env(env: Optional[Mapping[str, str]] = None) -> Dict[str, str]:
    return dict(os.environ if env is None else env)


def version() -> str:
    for base in (app_root(), app_root().parent.parent):
        try:
            text = (base / "VERSION").read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if text:
            return text
    try:
        from adverge import cli
        return str(cli.VERSION)
    except Exception:
        return "dev"


def build_info() -> Optional[Dict[str, Any]]:
    try:
        payload = json.loads((app_root() / "BUILD_INFO.json").read_text(
            encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def user_state_dir(env: Optional[Mapping[str, str]] = None) -> Path:
    source = _env(env)
    override = str(source.get("ADVERGE_STATE_DIR") or "").strip()
    if override:
        return Path(override).expanduser()
    base = str(source.get("XDG_STATE_HOME") or "").strip()
    root = Path(base).expanduser() if base else Path.home() / ".local" / "state"
    return root / APP_NAME


def user_cache_dir(env: Optional[Mapping[str, str]] = None) -> Path:
    source = _env(env)
    base = str(source.get("XDG_CACHE_HOME") or "").strip()
    root = Path(base).expanduser() if base else Path.home() / ".cache"
    return root / APP_NAME


def runtime_paths(port: int, env: Optional[Mapping[str, str]] = None) -> Dict[str, Path]:
    """Lock/pid live under the user state root; logs under the user cache."""
    state = user_state_dir(env) / "run"
    cache = user_cache_dir(env) / "logs"
    return {
        "lock": state / ("service-%d.lock" % int(port)),
        "pid": state / ("service-%d.pid" % int(port)),
        "log": cache / ("service-%d.log" % int(port)),
    }


def is_loopback_host(host: Optional[str]) -> bool:
    clean = str(host or "").strip().lower()
    if not clean:
        return False
    if clean in LOOPBACK_HOSTS:
        return True
    try:
        return ipaddress.ip_address(clean).is_loopback
    except ValueError:
        return False


def base_origin(host: str, port: int, scheme: str = "http") -> str:
    clean = str(host or DEFAULT_HOST)
    if ":" in clean and not clean.startswith("["):
        clean = "[%s]" % clean
    return "%s://%s:%d" % (scheme, clean, int(port))


def normalize_service_url(url: str) -> Dict[str, Any]:
    raw = str(url or "").strip()
    if not raw:
        raise LauncherError("invalid_service_url: URL is required", 2)
    if "://" not in raw:
        raw = "http://" + raw
    try:
        parts = urllib.parse.urlsplit(raw)
        port = parts.port
    except ValueError as exc:
        raise LauncherError("invalid_service_url: %s" % exc, 2) from exc
    scheme = (parts.scheme or "").lower()
    if scheme not in ("http", "https"):
        raise LauncherError("invalid_service_url: unsupported scheme %r" % scheme, 2)
    host = (parts.hostname or "").strip().lower()
    if not host:
        raise LauncherError("invalid_service_url: host is required", 2)
    if not is_loopback_host(host):
        raise LauncherError(
            "non_loopback_service: refusing %s; the launcher contacts only "
            "loopback (127.0.0.1/localhost/::1)" % raw, 2)
    if port is None:
        port = DEFAULT_PORT if scheme == "http" else 443
    if not (1 <= int(port) <= 65535):
        raise LauncherError("invalid_service_url: port out of range", 2)
    origin = base_origin(host, int(port), scheme)
    path = (parts.path or "").rstrip("/")
    if not path or path == "/":
        api_base = origin + "/api/v3"
    elif path.endswith("/api/v3"):
        api_base = origin + path
    else:
        api_base = origin + path + "/api/v3"
    return {"origin": origin, "api_base": api_base, "host": host,
            "port": int(port), "scheme": scheme}


def read_installed_env(path: Optional[str] = None) -> Dict[str, str]:
    target = Path(path or ENV_FILE)
    try:
        text = target.read_text(encoding="utf-8")
    except OSError:
        return {}
    values: Dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        if key in ("ADVERGE_HOST", "ADVERGE_PORT"):
            values[key] = value.strip().strip('"').strip("'")
    return values


def default_endpoint(env: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    source = _env(env)
    host = str(source.get("ADVERGE_HOST") or "").strip()
    port_raw = str(source.get("ADVERGE_PORT") or "").strip()
    if not host or not port_raw:
        env_file = str(source.get("PEERFORGE_CODING_ENV_FILE") or ENV_FILE)
        installed = read_installed_env(env_file)
        if not host:
            host = installed.get("ADVERGE_HOST", "")
        if not port_raw:
            port_raw = installed.get("ADVERGE_PORT", "")
    host = host or DEFAULT_HOST
    if not is_loopback_host(host):
        raise LauncherError(
            "non_loopback_service: ADVERGE_HOST %s is not loopback; the "
            "launcher only manages 127.0.0.1/localhost/::1" % host, 2)
    try:
        port = int(port_raw) if port_raw else DEFAULT_PORT
    except ValueError as exc:
        raise LauncherError("invalid_service_port: %r" % port_raw, 2) from exc
    if not (1 <= port <= 65535):
        raise LauncherError("invalid_service_port: %r" % port_raw, 2)
    origin = base_origin(host, port, "http")
    return {"origin": origin, "api_base": origin + "/api/v3",
            "host": host, "port": port, "scheme": "http"}


def health_status(api_base: str, timeout: float = 1.0) -> Dict[str, Any]:
    url = api_base.rstrip("/") + "/health"
    try:
        request = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(65536)
            status_code = int(getattr(response, "status", 200) or 200)
    except urllib.error.HTTPError as exc:
        return {"ok": False, "url": url, "status": "http_%s" % exc.code,
                "version": "—", "detail": "HTTP %s" % exc.code, "payload": {}}
    except (urllib.error.URLError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return {"ok": False, "url": url, "status": "unreachable",
                "version": "—", "detail": str(reason), "payload": {}}
    try:
        payload = json.loads(raw.decode("utf-8", "replace") or "{}")
    except ValueError:
        return {"ok": False, "url": url, "status": "invalid",
                "version": "—", "detail": "non-JSON health response",
                "payload": {}}
    if not isinstance(payload, dict):
        return {"ok": False, "url": url, "status": "invalid",
                "version": "—", "detail": "health response is not an object",
                "payload": {}}
    state = str(payload.get("status") or "").strip().lower()
    ok = status_code == 200 and (
        state in ("healthy", "ok", "degraded", "running", "ready")
        or (not state and bool(payload.get("version"))))
    return {"ok": ok, "url": url,
            "status": state or ("healthy" if ok else "unknown"),
            "version": str(payload.get("version") or "—"),
            "detail": "healthy" if ok else (
                "status=%s" % (state or "unknown")),
            "payload": payload}


def port_free(host: str, port: int) -> bool:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, int(port)))
        except OSError:
            return False
    return True


def choose_start_port(host: str, preferred: int) -> int:
    if port_free(host, preferred):
        return int(preferred)
    for port in range(int(preferred) + 1, min(65536, int(preferred) + 21)):
        if port_free(host, port):
            return port
    raise LauncherError(
        "service_port_unavailable: no free loopback port in %d..%d"
        % (int(preferred), int(preferred) + 20), 1)


def installed_tree(root: Optional[Path] = None) -> bool:
    path = Path(root or app_root()).resolve()
    return str(path) == "/opt/" + APP_NAME or str(path).startswith("/opt/")


def python_has_service_deps(interpreter: str, timeout: float = 6.0) -> bool:
    try:
        proc = subprocess.run(
            [interpreter, "-c", "import fastapi, uvicorn"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return proc.returncode == 0


def service_python(env: Optional[Mapping[str, str]] = None) -> str:
    source = _env(env)
    explicit = str(source.get("PEERFORGE_BACKEND_PYTHON") or "").strip()
    if explicit:
        return explicit
    if installed_tree():
        system_python = Path("/usr/bin/python3")
        if system_python.is_file():
            return str(system_python)
    return sys.executable or "python3"


def serve_argv(python: Optional[str] = None, port: int = DEFAULT_PORT) -> List[str]:
    return [python or service_python(), "-m", "adverge.cli", "serve",
            "--host", DEFAULT_HOST, "--port", str(int(port))]


def serve_passthrough_argv(args: Sequence[str], python: Optional[str] = None) -> List[str]:
    return [python or sys.executable, "-m", "adverge.cli", "serve", *args]


def tui_argv(args: Sequence[str], python: Optional[str] = None) -> List[str]:
    return [python or sys.executable, "-m", "adverge.cli", "tui", *args]


def gui_argv(args: Sequence[str], env: Optional[Mapping[str, str]] = None) -> List[str]:
    source = _env(env)
    explicit = str(source.get("PEERFORGE_GUI_LAUNCHER") or "").strip()
    if explicit:
        return [explicit, *args]
    native = app_root() / "gui" / "native" / "peerforge_native.py"
    if installed_tree():
        wrapper = Path("/usr/bin") / (APP_NAME + "-gui")
        if wrapper.is_file() and os.access(str(wrapper), os.X_OK):
            return [str(wrapper), *args]
    return [sys.executable, str(native), *args]


def service_environment(env: Optional[Mapping[str, str]] = None,
                        port: int = DEFAULT_PORT) -> Dict[str, str]:
    merged = _env(env)
    root = str(app_root())
    merged["ADVERGE_HOST"] = DEFAULT_HOST
    merged["ADVERGE_PORT"] = str(int(port))
    merged["ADVERGE_STATE_DIR"] = str(user_state_dir(env))
    merged["ADVERGE_USE_STATE_ROOT"] = "1"
    merged["PYTHONUNBUFFERED"] = "1"
    existing = [part for part in str(merged.get("PYTHONPATH") or "").split(os.pathsep)
                if part and part != root]
    merged["PYTHONPATH"] = os.pathsep.join([root] + existing)
    return merged


def tui_environment(api_base: str, env: Optional[Mapping[str, str]] = None) -> Dict[str, str]:
    merged = _env(env)
    merged["ADVERGE_API_BASE"] = api_base
    if not str(merged.get("ADVERGE_STATE_DIR") or "").strip():
        merged["ADVERGE_STATE_DIR"] = str(user_state_dir(env))
    return merged


def _secure_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(path, 0o700)
    except OSError:
        pass


@contextlib.contextmanager
def _file_lock(path: Path) -> Iterator[None]:
    _secure_dir(path.parent)
    handle = open(path, "a+", encoding="utf-8")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        finally:
            handle.close()


def _tail(path: Path, lines: int = 6) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return " | ".join(text.splitlines()[-lines:])


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _read_pid(path: Path) -> Optional[int]:
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return int(handle.read().strip())
    except (OSError, ValueError):
        return None


def _write_pid(path: Path, pid: int) -> None:
    _secure_dir(path.parent)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as handle:
        handle.write("%d\n" % int(pid))
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)


def _remove_pid(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass


def _ready_timeout(env: Optional[Mapping[str, str]] = None) -> float:
    source = _env(env)
    raw = str(source.get("PEERFORGE_LAUNCHER_READY_TIMEOUT") or "").strip()
    try:
        value = float(raw) if raw else READY_TIMEOUT
    except ValueError:
        value = READY_TIMEOUT
    return max(0.2, min(value, 120.0))


def wait_ready(api_base: str, timeout: Optional[float] = None,
               proc: Optional[subprocess.Popen] = None,
               log_path: Optional[Path] = None) -> Dict[str, Any]:
    limit = float(READY_TIMEOUT if timeout is None else timeout)
    deadline = time.monotonic() + limit
    last = health_status(api_base, timeout=min(0.5, max(0.05, limit)))
    while not last.get("ok"):
        if proc is not None and proc.poll() is not None:
            tail = _tail(log_path) if log_path else ""
            raise LauncherError(
                "service_start_failed: service exited with code %s%s"
                % (proc.returncode, (" · " + tail) if tail else ""), 1)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            tail = _tail(log_path) if log_path else ""
            raise LauncherError(
                "service_start_timeout: service did not become healthy within "
                "%.1fs%s" % (limit, (" · " + tail) if tail else ""), 1)
        time.sleep(min(READY_INTERVAL, remaining))
        last = health_status(api_base, timeout=min(0.5, max(0.05, remaining)))
    return last


def _verify_trust_plane(env: Dict[str, str], python: str) -> None:
    script = app_root() / "scripts" / "verify_trust_plane.py"
    if not script.is_file():
        return
    try:
        proc = subprocess.run(
            [python, str(script), "--require-read-only", "--root", str(app_root())],
            cwd=str(app_root()), env=env, capture_output=True, text=True,
            timeout=30, check=False)
    except (OSError, subprocess.SubprocessError) as exc:
        raise LauncherError("trust_plane_refused: %s" % exc, 1) from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        raise LauncherError(
            "trust_plane_refused: %s" % (detail[-1] if detail else
                                         "read-only trust plane expected"), 1)


def _stop_process(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
    except (OSError, ProcessLookupError):
        try:
            proc.terminate()
        except OSError:
            pass
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except (OSError, ProcessLookupError):
            try:
                proc.kill()
            except OSError:
                pass


def start_or_reuse_service(env: Optional[Mapping[str, str]] = None,
                           preferred_port: Optional[int] = None) -> Dict[str, Any]:
    source = _env(env)
    endpoint = default_endpoint(source)
    host = DEFAULT_HOST
    preferred = int(preferred_port or endpoint["port"])
    port = choose_start_port(host, preferred)
    origin = base_origin(host, port, "http")
    api_base = origin + "/api/v3"
    health = health_status(api_base)
    if health.get("ok"):
        return {"origin": origin, "api_base": api_base, "host": host,
                "port": port, "started": False, "reused": True,
                "health": health}
    paths = runtime_paths(port, source)
    with _file_lock(paths["lock"]):
        health = health_status(api_base)
        if health.get("ok"):
            return {"origin": origin, "api_base": api_base, "host": host,
                    "port": port, "started": False, "reused": True,
                    "health": health}
        existing_pid = _read_pid(paths["pid"])
        if existing_pid and _pid_alive(existing_pid):
            health = wait_ready(api_base, timeout=_ready_timeout(source),
                                log_path=paths["log"])
            return {"origin": origin, "api_base": api_base, "host": host,
                    "port": port, "started": False, "reused": True,
                    "health": health, "pid": existing_pid}
        if existing_pid:
            _remove_pid(paths["pid"])
        python = service_python(source)
        service_env = service_environment(source, port)
        if installed_tree() or str(source.get("PEERFORGE_TRUST_PLANE_READ_ONLY")
                                   or "").strip() == "1":
            service_env["PEERFORGE_TRUST_PLANE_READ_ONLY"] = "1"
            _verify_trust_plane(service_env, python)
        _secure_dir(paths["log"].parent)
        try:
            if paths["log"].is_file() and paths["log"].stat().st_size > MAX_LOG_BYTES:
                paths["log"].unlink()
        except OSError:
            pass
        try:
            fd = os.open(str(paths["log"]), os.O_WRONLY | os.O_CREAT | os.O_APPEND,
                         0o600)
            log_handle = os.fdopen(fd, "ab", buffering=0)
        except OSError as exc:
            raise LauncherError("service_start_failed: cannot open log %s (%s)"
                                % (paths["log"], exc), 1) from exc
        argv = serve_argv(python, port)
        try:
            proc = subprocess.Popen(
                argv, cwd=str(app_root()), env=service_env,
                stdin=subprocess.DEVNULL, stdout=log_handle,
                stderr=subprocess.STDOUT, start_new_session=True, close_fds=True)
        except OSError as exc:
            log_handle.close()
            raise LauncherError("service_start_failed: cannot start %s (%s)"
                                % (argv[0], exc), 1) from exc
        finally:
            try:
                log_handle.close()
            except OSError:
                pass
        _write_pid(paths["pid"], proc.pid)
        try:
            health = wait_ready(api_base, timeout=_ready_timeout(source),
                                proc=proc, log_path=paths["log"])
        except LauncherError:
            _stop_process(proc)
            _remove_pid(paths["pid"])
            raise
        return {"origin": origin, "api_base": api_base, "host": host,
                "port": port, "started": True, "reused": False,
                "health": health, "pid": proc.pid, "log": str(paths["log"])}


def resolve_service(env: Optional[Mapping[str, str]] = None,
                    explicit_url: Optional[str] = None,
                    no_start: bool = False,
                    once: bool = False) -> Dict[str, Any]:
    """Attach to a healthy loopback service or start the user-owned service."""
    source = _env(env)
    if explicit_url:
        endpoint = normalize_service_url(explicit_url)
        health = health_status(endpoint["api_base"])
        if health.get("ok"):
            return {**endpoint, "started": False, "reused": True,
                    "health": health, "explicit": True}
        if once and not no_start:
            return {**endpoint, "started": False, "reused": False,
                    "health": health, "explicit": True, "unavailable": True}
        raise LauncherError(
            "service_unavailable: cannot attach to %s (%s)"
            % (endpoint["api_base"], health.get("detail") or "unreachable"), 1)
    endpoint = default_endpoint(source)
    health = health_status(endpoint["api_base"])
    if health.get("ok"):
        return {**endpoint, "started": False, "reused": True, "health": health}
    if once:
        if no_start:
            raise LauncherError(
                "service_unavailable: %s (%s; --no-start)"
                % (endpoint["api_base"], health.get("detail") or "unreachable"), 1)
        return {**endpoint, "started": False, "reused": False,
                "health": health, "unavailable": True}
    if no_start:
        raise LauncherError(
            "service_unavailable: %s (%s; --no-start)"
            % (endpoint["api_base"], health.get("detail") or "unreachable"), 1)
    result = start_or_reuse_service(source, preferred_port=endpoint["port"])
    return result


# ------------------------------------------------------------------ actions


def _execute(argv: Sequence[str], env: Optional[Mapping[str, str]] = None,
             cwd: Optional[Path] = None, replace: bool = False) -> int:
    source = dict(os.environ if env is None else env)
    workdir = str(cwd or app_root())
    try:
        proc = subprocess.run(list(argv), env=source, cwd=workdir)
    except OSError as exc:
        raise LauncherError("launch_failed: %s (%s)" % (argv[0], exc), 1) from exc
    return int(proc.returncode)


def run_tui(args: Sequence[str], api_base: str,
            env: Optional[Mapping[str, str]] = None) -> int:
    child_env = tui_environment(api_base, env)
    return _execute(tui_argv(args), env=child_env, cwd=app_root())


def open_web(url: str, env: Optional[Mapping[str, str]] = None) -> int:
    source = _env(env)
    opener = shutil.which("xdg-open", path=source.get("PATH"))
    if not opener:
        raise LauncherError(
            "web_open_unavailable: xdg-open was not found on PATH; open %s "
            "in a browser" % url, 1)
    try:
        proc = subprocess.run([opener, url], env=source,
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                              text=True)
    except OSError as exc:
        raise LauncherError("web_open_unavailable: %s" % exc, 1) from exc
    if proc.returncode != 0:
        detail = (getattr(proc, "stderr", "") or "").strip().splitlines()
        raise LauncherError(
            "web_open_failed: xdg-open exited %s%s"
            % (proc.returncode, (" (%s)" % detail[-1]) if detail else ""), 1)
    print("web console: %s" % url)
    return 0


def doctor_lines(env: Optional[Mapping[str, str]] = None,
                 explicit_url: Optional[str] = None) -> Tuple[List[str], bool]:
    source = _env(env)
    if explicit_url:
        endpoint = normalize_service_url(explicit_url)
        endpoint["explicit"] = True
    else:
        endpoint = default_endpoint(source)
    health = health_status(endpoint["api_base"])
    lines = [APP_TITLE + " launcher", "version: %s" % version()]
    build = build_info()
    if build:
        lines.append("build: version=%s commit=%s dirty=%s" % (
            build.get("version") or version(),
            build.get("commit") or "unknown",
            str(build.get("dirty")).lower()
            if isinstance(build.get("dirty"), bool) else "unknown"))
    else:
        lines.append("build: unavailable (no BUILD_INFO.json in this tree)")
    if health.get("ok"):
        lines.append("service: healthy · %s · status=%s · version=%s" % (
            health["url"], health["status"], health["version"]))
    else:
        lines.append("service: unavailable · %s · %s" % (
            health["url"], health.get("detail") or "unreachable"))
    lines.append("loopback: only 127.0.0.1/localhost/::1 is contacted; service "
                 "bind is loopback-only; bearer env/key-file first, loopback "
                 "pf_console_session cookie fallback on 401; no key is printed")
    lines.append("state: %s" % user_state_dir(source))
    lines.append("cache: %s" % user_cache_dir(source))
    try:
        from adverge.config_loader import config_path
        config = str(config_path())
    except Exception:
        config = "unavailable"
    lines.append("config: %s" % config)
    try:
        from adverge.tui_views import model as tui_model
        auth = tui_model.resolve_auth(source)
        source_text = str(auth.get("source") or "none")
        hint = tui_model.auth_hint(auth)
        lines.append("auth source: %s · %s" % (source_text, hint))
    except Exception as exc:
        lines.append("auth source: unavailable (%s)" % type(exc).__name__)
    return lines, bool(health.get("ok"))


def _version_text() -> str:
    return "%s %s" % (APP_TITLE, version())


def _fail(message: str, code: int) -> int:
    print("ERROR: %s" % message, file=sys.stderr)
    return int(code)


def _usage_error(message: str) -> int:
    print("usage: coding [--tui | --gui | --web | --serve | --doctor] "
          "[--service URL] [--no-start] [--once] [--help] [--version]",
          file=sys.stderr)
    print("ERROR: %s" % message, file=sys.stderr)
    return 2


def _extract_tui_rest(rest: Sequence[str], no_start: bool,
                      service_url: str) -> Tuple[List[str], bool, str]:
    cleaned: List[str] = []
    pos = 0
    while pos < len(rest):
        follow = rest[pos]
        if follow == "--no-start":
            no_start = True
            pos += 1
            continue
        if follow == "--service":
            if pos + 1 >= len(rest):
                raise LauncherError("invalid_option: --service needs a URL", 2)
            service_url = rest[pos + 1]
            pos += 2
            continue
        if follow.startswith("--service="):
            service_url = follow.split("=", 1)[1]
            pos += 1
            continue
        cleaned.append(follow)
        pos += 1
    return cleaned, no_start, service_url


def parse_args(argv: Sequence[str]) -> Dict[str, Any]:
    """Parse launcher options, preserving mode passthrough arguments."""
    args = list(argv)
    mode = ""
    service_url = ""
    no_start = False
    once = False
    passthrough: List[str] = []
    index = 0
    tui_value_options = {"--width", "--height", "--interval", "--view", "--workspace",
                         "--strategy-task-dir", "--strategy-task-id"}
    while index < len(args):
        token = args[index]
        if mode in ("serve", "gui"):
            passthrough = args[index:]
            break
        if token == "--tui":
            mode = "tui"
            passthrough, no_start, service_url = _extract_tui_rest(
                args[index + 1:], no_start, service_url)
            break
        if token in ("--help", "-h"):
            return {"action": "help"}
        if token == "--version":
            return {"action": "version"}
        if token == "--gui":
            mode = "gui"
            index += 1
            continue
        if token == "--web":
            mode = "web"
            index += 1
            continue
        if token == "--serve":
            mode = "serve"
            index += 1
            continue
        if token == "--doctor":
            mode = "doctor"
            index += 1
            continue
        if token == "--once":
            once = True
            index += 1
            continue
        if token == "--no-start":
            no_start = True
            index += 1
            continue
        if token == "--service":
            if index + 1 >= len(args):
                raise LauncherError("invalid_option: --service needs a URL", 2)
            service_url = args[index + 1]
            index += 2
            continue
        if token.startswith("--service="):
            service_url = token.split("=", 1)[1]
            index += 1
            continue
        if token == "--":
            index += 1
            passthrough = args[index:]
            break
        if token.startswith("-"):
            if token in tui_value_options:
                if index + 1 >= len(args):
                    raise LauncherError("invalid_option: %s needs a value" % token, 2)
                if not mode:
                    mode = "tui"
                if mode == "tui":
                    passthrough.extend([token, args[index + 1]])
                    index += 2
                    continue
                raise LauncherError("invalid_option: %s is not valid for --%s"
                                    % (token, mode), 2)
            raise LauncherError("invalid_option: unknown option %s" % token, 2)
        # Positional arguments are only meaningful as TUI passthrough after an
        # explicit TUI/once selection; no-mode extra words are a usage error.
        if not mode and (once or passthrough):
            mode = "tui"
        if mode == "tui":
            passthrough.append(token)
            index += 1
            continue
        raise LauncherError("invalid_option: unexpected argument %r" % token, 2)
    if mode == "":
        mode = "tui"
    if once:
        if mode != "tui":
            raise LauncherError("invalid_option: --once is valid only for the TUI", 2)
        if "--once" not in passthrough:
            passthrough.insert(0, "--once")
    if mode == "web" and passthrough:
        raise LauncherError("invalid_option: --web takes no extra arguments", 2)
    if mode == "doctor" and passthrough:
        raise LauncherError("invalid_option: --doctor takes no extra arguments", 2)
    return {"action": "run", "mode": mode, "service": service_url,
            "no_start": no_start, "once": once or ("--once" in passthrough),
            "passthrough": passthrough, "explicit_tui": bool(
                "--tui" in list(argv)),
            "explicit_mode": mode if mode != "tui" else (
                "tui" if any(tok in ("--tui", "--once") for tok in argv) else "")}


def _tui_help_requested(args: Sequence[str]) -> bool:
    return any(token in ("--help", "-h") for token in args)


def main(argv: Optional[Sequence[str]] = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if raw and raw[0] == "adversarial":
        from adverge.adversarial.cli import main as adversarial_main
        return int(adversarial_main(raw[1:]))
    if raw and raw[0] == "strategy":
        from adverge.cli import main as cli_main
        return int(cli_main(raw))
    try:
        parsed = parse_args(raw)
    except LauncherError as exc:
        if str(exc).startswith("invalid_option"):
            return _usage_error(str(exc))
        return _fail(str(exc), exc.exit_code)
    action = parsed.get("action")
    if action == "help":
        print(USAGE, end="")
        return 0
    if action == "version":
        print(_version_text())
        return 0
    mode = parsed["mode"]
    explicit_url = parsed["service"] or None
    no_start = parsed["no_start"]
    once = parsed["once"]
    passthrough = list(parsed["passthrough"])
    env = dict(os.environ)
    try:
        if mode == "serve":
            # Preserve existing serve arguments and behaviour; the CLI owns
            # loopback refusal and bind resolution.
            return _execute(serve_passthrough_argv(passthrough), env=env,
                            cwd=app_root())
        if mode == "gui":
            return _execute(gui_argv(passthrough, env), env=env,
                            cwd=app_root())
        if mode == "doctor":
            lines, healthy = doctor_lines(env, explicit_url)
            for line in lines:
                print(line)
            return 0 if healthy else 1
        if mode == "tui" and _tui_help_requested(passthrough):
            # TUI help/usage must not start a service.
            return run_tui(passthrough, default_endpoint(env)["api_base"], env)
        if mode == "tui" and not parsed["explicit_mode"] \
                and not (sys.stdin.isatty() and sys.stdout.isatty()):
            return _usage_error(
                "interactive TUI requires a TTY; use --once for a snapshot, "
                "or --tui/--web/--gui/--serve/--doctor")
        if once:
            result = resolve_service(env, explicit_url=explicit_url,
                                     no_start=no_start, once=True)
            return run_tui(passthrough, result["api_base"], env)
        if mode == "web":
            result = resolve_service(env, explicit_url=explicit_url,
                                     no_start=no_start, once=False)
            return open_web(result["origin"] + "/", env)
        result = resolve_service(env, explicit_url=explicit_url,
                                 no_start=no_start, once=False)
        return run_tui(passthrough, result["api_base"], env)
    except LauncherError as exc:
        return _fail(str(exc), exc.exit_code)
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
