#!/usr/bin/env python3
"""PeerForge Adverge — native desktop shell for Linux (Part 360).

A real GTK window, not a browser tab. WebKit2 renders the same eight-surface
shell the service already serves; the FastAPI engine runs as a managed child
on loopback and is stopped when the window closes.

Design rules this file obeys:

* It contains no engine logic. It reads no ledger, computes no spend, and
  re-implements no routing. It starts the service and points a view at it.
* The service binds loopback only and receives a fresh API key through the
  environment. The key is never placed on a command line, where ``ps`` would
  reveal it.
* Navigation is origin-pinned. A link to the documentation or any other site
  opens in the user's browser; the native window cannot be navigated away from
  the local engine.
* ``gi`` is imported lazily, so the module imports under a headless test
  interpreter that has no GTK stack.

The launcher is deliberately usable in three ways:

    peerforge-adverge-coding-gui                 # managed sidecar, port 8765
    peerforge-adverge-coding-gui --port 8766     # managed sidecar, chosen port
    peerforge-adverge-coding-gui --url URL       # attach to a running engine

When the requested port is already a PeerForge engine, the launcher attaches
instead of starting a second copy. That keeps the web origin stable, which is
what makes theme, density, and contrast preferences survive a restart.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets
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
from typing import Iterable, Optional

# Software compositing by default (Part 375). WebKitGTK loses its paint surface
# on a window state change — maximize, tile, a move to another monitor — when
# accelerated compositing is unavailable, and the window keeps its frame while
# the page goes blank until the process restarts. Reproduction on this machine:
# launch, let the shell paint, `wmctrl -b add,maximized_vert,maximized_horz`,
# then a capture shows the title bar over an empty page. This must be set before
# `gi` loads WebKit, so it sits at module import; an operator who needs the GPU
# sets the variable themselves, and `setdefault` leaves that choice intact.
os.environ.setdefault("WEBKIT_DISABLE_COMPOSITING_MODE", "1")
# WebKitGTK's DMA-BUF renderer aborts with EGL_NOT_INITIALIZED when the user
# cannot open the GPU render node; use the shared-memory fallback by default.
os.environ.setdefault("WEBKIT_DISABLE_DMABUF_RENDERER", "1")

APP_NAME = "peerforge-adverge-coding"
# Two names, deliberately: PRODUCT_NAME is the identity the service reports on
# `/api/v3/info`; APP_TITLE is what the OS window and application menu show.
# The research build uses the same product name, so the coding client adds the
# qualifier the desktop entry and the job-search build already use.
PRODUCT_NAME = "PeerForge Adverge"
APP_TITLE = "PeerForge Adverge Coding"
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
READY_TIMEOUT = 40.0
LOOPBACK_NAMES = {"127.0.0.1", "localhost", "::1"}


class NativeDependencyError(RuntimeError):
    """A display, GTK, or WebKit dependency is missing."""


class BackendError(RuntimeError):
    """The FastAPI sidecar did not become healthy."""


# ----------------------------------------------------------------- locate bits
def repo_root() -> Path:
    """Return the checkout or installed tree that contains this launcher."""
    return Path(__file__).resolve().parents[2]


def state_home() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / APP_NAME


def data_home() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / APP_NAME


def backend_log() -> Path:
    return state_home() / "native.log"


def icon_path() -> Path:
    """The installed icon first, then the checkout copy."""
    installed = Path("/usr/share/icons/hicolor/scalable/apps") / (APP_NAME + ".svg")
    if installed.is_file():
        return installed
    return repo_root() / "packaging" / "debian" / (APP_NAME + ".svg")


# ------------------------------------------------------------------- URL rules
def base_origin(host: str, port: int, scheme: str = "http") -> str:
    if ":" in host and not host.startswith("["):
        host = "[" + host + "]"
    return "%s://%s:%d" % (scheme, host, port)


def display_available() -> bool:
    """A GUI process needs a display server, not just a GTK install."""
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def is_loopback_url(url: str) -> bool:
    try:
        parsed = urllib.parse.urlsplit(url)
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https"):
        return False
    return (parsed.hostname or "").lower() in LOOPBACK_NAMES


def _effective_port(parts: urllib.parse.SplitResult) -> int:
    if parts.port:
        return parts.port
    return 443 if parts.scheme == "https" else 80


def is_allowed_navigation(url: str, origin: str) -> bool:
    """True only for the engine origin (and about:blank).

    The web shell is hash-routed, so every in-app route shares the origin.
    Anything else is external and is handed to the desktop browser by the
    caller, never loaded inside the privileged window.
    """
    if url in ("", "about:blank"):
        return True
    try:
        candidate = urllib.parse.urlsplit(url)
        allowed = urllib.parse.urlsplit(origin)
    except ValueError:
        return False
    if candidate.scheme != allowed.scheme:
        return False
    if (candidate.hostname or "").lower() != (allowed.hostname or "").lower():
        return False
    return _effective_port(candidate) == _effective_port(allowed)


def should_open_external(url: str, origin: str) -> bool:
    """True for a web link that must leave the privileged window.

    The shell marks every external ``http(s)`` link ``target=_blank``. WebKit
    reports that as a *new-window* action, not as an in-view navigation, so the
    navigation policy alone does not see it. One helper decides both paths and
    keeps the rule testable without a display.
    """
    if not isinstance(url, str) or not url.startswith(("http://", "https://")):
        return False
    return not is_allowed_navigation(url, origin)


def _download_directory() -> Path:
    """The user's Downloads folder, with a portable fallback."""
    try:
        from gi.repository import GLib
        preferred = GLib.get_user_special_dir(
            GLib.UserDirectory.DIRECTORY_DOWNLOAD)
        if preferred:
            return Path(preferred)
    except Exception:
        pass
    return Path.home() / "Downloads"


def _safe_download_name(suggested: str) -> str:
    """Reduce a server-suggested name to one harmless path component."""
    name = Path(str(suggested or "")).name
    name = re.sub(r"[^A-Za-z0-9._ -]+", "_", name).strip(" .")
    if not name:
        return "peerforge-download"
    stem, suffix = Path(name).stem, Path(name).suffix
    if len(name) > 120:
        name = (stem[:120 - len(suffix)] + suffix) if suffix else stem[:120]
    return name


def download_destination(suggested: str, folder: Optional[Path] = None) -> Path:
    """Choose a collision-free destination without leaving ``folder``.

    ``suggested`` is untrusted: it is a response header echoed by a server.
    ``Path(...).name`` plus the character filter means ``../../x`` and
    ``a/b`` cannot escape the download directory. An existing file is never
    overwritten; the next free ``-N`` suffix is used.
    """
    directory = Path(folder) if folder is not None else _download_directory()
    directory.mkdir(parents=True, exist_ok=True)
    name = _safe_download_name(suggested)
    stem, suffix = Path(name).stem, Path(name).suffix
    candidate = directory / name
    index = 1
    # `is_symlink()` covers a broken symlink, which `exists()` reports false
    # for; writing through it would leave the chosen folder.
    while candidate.exists() or candidate.is_symlink():
        candidate = directory / ("%s-%d%s" % (stem, index, suffix))
        index += 1
    return candidate


# ------------------------------------------------------------------ networking
def port_is_free(host: str, port: int) -> bool:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
        except OSError:
            return False
    return True


def free_port(host: str = DEFAULT_HOST) -> int:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def _get_json(url: str, timeout: float = 1.0) -> Optional[dict]:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            if response.status != 200:
                return None
            return json.loads(response.read().decode("utf-8", "replace"))
    except (OSError, ValueError, urllib.error.URLError):
        return None


def peerforge_at(host: str, port: int, timeout: float = 0.8) -> bool:
    """True when an engine, not merely a listener, owns the port."""
    payload = _get_json(base_origin(host, port) + "/api/v3/info", timeout=timeout)
    return bool(payload and payload.get("service_name") == PRODUCT_NAME)


def choose_endpoint(host: str, requested: Optional[int]) -> tuple[int, bool]:
    """Return ``(port, attach)``.

    ``attach`` means an engine already answers on the requested port and no
    sidecar must be started. A requested port owned by an unrelated process is
    not reused: the launcher falls back to a free port and says so in the log.
    """
    wanted = int(requested or DEFAULT_PORT)
    if wanted <= 0:
        return free_port(host), False
    if port_is_free(host, wanted):
        return wanted, False
    if peerforge_at(host, wanted):
        return wanted, True
    return free_port(host), False


# --------------------------------------------------------------- backend setup
def _python_has_backend(interpreter: str, timeout: float = 6.0) -> bool:
    try:
        result = subprocess.run(
            [interpreter, "-c", "import fastapi, uvicorn"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def backend_candidates() -> Iterable[str]:
    explicit = os.environ.get("PEERFORGE_BACKEND_PYTHON")
    if explicit:
        yield explicit
    root = repo_root()
    for relative in (".venv/bin/python", "venv/bin/python", "env/bin/python"):
        candidate = root / relative
        if candidate.is_file():
            yield str(candidate)
    yield sys.executable
    found = shutil.which("python3")
    if found:
        yield found


def resolve_backend_python() -> Optional[str]:
    seen = set()
    for candidate in backend_candidates():
        key = os.path.realpath(candidate) if os.path.exists(candidate) else candidate
        if key in seen:
            continue
        seen.add(key)
        if _python_has_backend(candidate):
            return candidate
    return None


def backend_command(python: str, host: str, port: int) -> list[str]:
    return [python, "-m", "uvicorn", "gui.backend.main:app",
            "--host", host, "--port", str(port), "--log-level", "warning"]


def backend_environment(host: str, port: int, key: str) -> dict[str, str]:
    env = os.environ.copy()
    env["ADVERGE_HOST"] = host
    env["ADVERGE_PORT"] = str(port)
    env["ADVERGE_API_KEY"] = key
    env["ADVERGE_STATE_DIR"] = str(state_home())
    env["PYTHONUNBUFFERED"] = "1"
    return env


def _tail(path: Path, lines: int = 18) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    return "\n".join(text.splitlines()[-lines:])


def start_backend(python: str, host: str, port: int, key: str) -> subprocess.Popen:
    log = backend_log()
    log.parent.mkdir(parents=True, exist_ok=True)
    # The log is append-only across launches; bound it so a run that dies in a
    # loop cannot fill the user's state directory.
    try:
        if log.stat().st_size > 1_000_000:
            log.unlink()
    except OSError:
        pass
    handle = log.open("ab", buffering=0)
    return subprocess.Popen(
        backend_command(python, host, port),
        cwd=str(repo_root()),
        env=backend_environment(host, port, key),
        stdin=subprocess.DEVNULL,
        stdout=handle,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )


def wait_for_backend(host: str, port: int, proc: subprocess.Popen,
                     timeout: float = READY_TIMEOUT) -> None:
    deadline = time.monotonic() + timeout
    url = base_origin(host, port) + "/api/v3/health"
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            detail = _tail(backend_log())
            raise BackendError(
                "The engine exited with status %s before it became ready.\n%s"
                % (proc.returncode, detail))
        payload = _get_json(url, timeout=0.8)
        if payload and payload.get("status") in ("healthy", "ok"):
            return
        time.sleep(0.15)
    raise BackendError(
        "The engine did not answer %s within %.0f seconds.\n%s"
        % (url, timeout, _tail(backend_log())))


def stop_backend(proc: Optional[subprocess.Popen]) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass
    except OSError:
        pass


# ---------------------------------------------------------------------- GTK UI
def _load_gtk():
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        gi.require_version("WebKit2", "4.1")
        from gi.repository import Gdk, GLib, Gtk, WebKit2
    except (ImportError, ValueError) as exc:
        raise NativeDependencyError(
            "The native client needs GTK 3 and WebKit2 4.1.\n"
            "Install python3-gi, gir1.2-gtk-3.0, and gir1.2-webkit2-4.1.\n"
            "Detail: %s" % exc) from exc
    return Gdk, GLib, Gtk, WebKit2


def _message(Gtk, title: str, detail: str = "", kind: str = "error") -> None:
    message_type = Gtk.MessageType.ERROR if kind == "error" else Gtk.MessageType.INFO
    dialog = Gtk.MessageDialog(
        message_type=message_type,
        buttons=Gtk.ButtonsType.CLOSE,
        text=title,
    )
    if detail:
        dialog.format_secondary_text(detail)
    dialog.run()
    dialog.destroy()


def _install_signals(GLib, Gtk) -> None:
    """Make Ctrl+C close the window instead of orphaning the sidecar."""
    def quit_(*_):
        Gtk.main_quit()
        return False

    for number in (signal.SIGINT, signal.SIGTERM):
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, number, quit_)


def _native_window(Gtk, Gdk, GLib, WebKit2, url: str, origin: str,
                   on_close) -> int:
    GLib.set_prgname(APP_NAME)
    GLib.set_application_name(APP_TITLE)
    _install_signals(GLib, Gtk)
    # The shell is dark; a light system theme would put a bright title bar on
    # top of it. Ask GTK for the dark variant before any window is created.
    gtk_settings = Gtk.Settings.get_default()
    if gtk_settings is not None:
        gtk_settings.set_property("gtk-application-prefer-dark-theme", True)

    data = data_home()
    manager = WebKit2.WebsiteDataManager(
        base_data_directory=str(data / "webkit"),
        base_cache_directory=str(data / "webkit-cache"),
    )
    context = WebKit2.WebContext.new_with_website_data_manager(manager)
    view = WebKit2.WebView.new_with_context(context)

    settings = view.get_settings()
    settings.set_enable_developer_extras(False)
    settings.set_enable_smooth_scrolling(True)
    settings.set_javascript_can_open_windows_automatically(False)
    settings.set_enable_media_stream(False)
    settings.set_enable_webrtc(False)

    # prgname becomes WM_CLASS instance; the program class must match the
    # desktop entry's StartupWMClass so the launcher groups the window. Set the
    # class before the first window exists; setting it afterwards left the
    # class as the script filename on this GTK build.
    Gdk.set_program_class(APP_TITLE)
    window = Gtk.Window()
    window.set_title(APP_TITLE)
    window.set_default_size(1440, 900)
    window.set_size_request(960, 640)
    icon = icon_path()
    if icon.is_file():
        try:
            window.set_icon_from_file(str(icon))
        except GLib.Error:
            pass

    header = Gtk.HeaderBar()
    header.set_show_close_button(True)
    header.set_title(APP_TITLE)
    header.set_subtitle("local engine")
    menu_button = Gtk.MenuButton()
    menu_button.set_tooltip_text(
        "Reload, open in browser, open data folder, copy engine URL, about")
    menu_button.set_image(Gtk.Image.new_from_icon_name(
        "open-menu-symbolic", Gtk.IconSize.BUTTON))
    menu_button.set_always_show_image(True)
    popover = Gtk.Popover.new(menu_button)
    menu_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    menu_box.set_margin_top(6)
    menu_box.set_margin_bottom(6)
    menu_box.set_margin_start(6)
    menu_box.set_margin_end(6)

    def menu_item(label: str, callback) -> None:
        item = Gtk.ModelButton()
        item.set_label(label)
        item.connect("clicked", callback)
        menu_box.add(item)

    menu_item("Reload", lambda *_: view.reload())
    menu_item("Open in browser", lambda *_: _open_in_browser(
        Gtk, window, view, url, Gdk))
    menu_item("Open data folder", lambda *_: _open_folder(
        Gtk, window, data, Gdk))
    menu_item("Copy engine URL", lambda *_: _copy_url(Gtk, Gdk, url))
    menu_item("About", lambda *_: _about(Gtk, window, url))
    menu_box.show_all()
    popover.add(menu_box)
    menu_button.set_popover(popover)
    header.pack_end(menu_button)
    window.set_titlebar(header)

    def on_policy(view_, decision, decision_type):
        if decision_type != WebKit2.PolicyDecisionType.NAVIGATION_ACTION:
            return False
        action = decision.get_navigation_action()
        request = action.get_request()
        target = request.get_uri() if request else ""
        if is_allowed_navigation(target, origin):
            return False
        decision.ignore()
        if should_open_external(target, origin):
            Gtk.show_uri_on_window(window, target, Gdk.CURRENT_TIME)
        return True

    view.connect("decide-policy", on_policy)

    def on_create(view_, action):
        """`target=_blank` arrives here, not through the navigation policy."""
        request = action.get_request()
        target = request.get_uri() if request else ""
        if should_open_external(target, origin):
            Gtk.show_uri_on_window(window, target, Gdk.CURRENT_TIME)
        return None  # never create a second privileged WebView

    view.connect("create", on_create)

    def on_download_started(context_, download):
        """Save shell exports instead of silently dropping the download.

        The shell offers blob downloads (run JSON, preferences). WebKit does
        not choose a destination on its own, so an unhandled signal looks like
        a dead control. The file goes to Downloads under a sanitised name and
        an existing file is never overwritten.
        """
        suggested = "peerforge-download"
        try:
            response = download.get_response()
            if response is not None:
                suggested = response.get_suggested_filename() or suggested
        except Exception:
            pass
        try:
            destination = download_destination(suggested)
        except OSError:
            # A read-only or absent Downloads folder must not turn a click into
            # a traceback; the app's own data folder is the bounded fallback.
            try:
                destination = download_destination(
                    suggested, data_home() / "downloads")
            except OSError as exc:
                _message(Gtk, "No writable download folder.",
                         "%s\n%s" % (data_home(), exc))
                return
        try:
            download.set_destination(destination.as_uri())
            download.set_allow_overwrite(False)
        except Exception as exc:
            _message(Gtk, "The download could not be saved.",
                     "%s\n%s" % (destination, exc))
            return

        def finished(_download):
            print("[native] downloaded %s" % destination, flush=True)

        def failed(_download, error):
            _message(Gtk, "The download did not finish.",
                     "%s\n%s" % (destination, error))

        download.connect("finished", finished)
        download.connect("failed", failed)

    context.connect("download-started", on_download_started)

    def on_load_failed(view_, event, uri, error):
        _message(Gtk, "The shell did not load.",
                 "%s\n%s" % (uri, error))
        return True

    view.connect("load-failed", on_load_failed)

    accel = Gtk.AccelGroup()
    window.add_accel_group(accel)
    key, mods = Gtk.accelerator_parse("<Control>r")
    accel.connect(key, mods, Gtk.AccelFlags.VISIBLE, lambda *_: view.reload())
    key, mods = Gtk.accelerator_parse("<Control><Alt>b")
    accel.connect(key, mods, Gtk.AccelFlags.VISIBLE,
                  lambda *_: _open_in_browser(Gtk, window, view, url, Gdk))
    key, mods = Gtk.accelerator_parse("<Control><Alt>d")
    accel.connect(key, mods, Gtk.AccelFlags.VISIBLE,
                  lambda *_: _open_folder(Gtk, window, data, Gdk))
    key, mods = Gtk.accelerator_parse("<Control>q")
    accel.connect(key, mods, Gtk.AccelFlags.VISIBLE, lambda *_: window.destroy())
    key, mods = Gtk.accelerator_parse("F11")
    accel.connect(key, mods, Gtk.AccelFlags.VISIBLE,
                  lambda *_: _toggle_fullscreen(window, Gdk))

    window.connect("destroy", lambda *_: (on_close(), Gtk.main_quit()))
    window.add(view)
    window.show_all()
    view.load_uri(url)
    Gtk.main()
    return 0


def _open_in_browser(Gtk, window, view, fallback: str, Gdk) -> None:
    """Open the current shell route in the desktop browser.

    The native window is the same surface; this is a comparison/debug path, not
    a second application. Keep the current hash so the browser lands on the
    surface the user is looking at.
    """
    target = ""
    try:
        target = view.get_uri() or ""
    except Exception:
        pass
    if not target or target == "about:blank":
        target = fallback
    Gtk.show_uri_on_window(window, target, Gdk.CURRENT_TIME)


def _open_folder(Gtk, window, folder: Path, Gdk) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    Gtk.show_uri_on_window(window, folder.as_uri(), Gdk.CURRENT_TIME)


def _copy_url(Gtk, Gdk, url: str) -> None:
    clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    clipboard.set_text(url, -1)
    clipboard.store()


def _toggle_fullscreen(window, Gdk) -> None:
    gdk_window = window.get_window()
    if gdk_window is not None and gdk_window.get_state() & Gdk.WindowState.FULLSCREEN:
        window.unfullscreen()
    else:
        window.fullscreen()


def _about(Gtk, window, url: str) -> None:
    dialog = Gtk.AboutDialog(transient_for=window, modal=True)
    dialog.set_program_name(APP_TITLE)
    dialog.set_version("9.10")
    dialog.set_comments(
        "Native shell around the local adversary-convergence engine.\n"
        "Engine: %s" % url)
    dialog.run()
    dialog.destroy()


# ------------------------------------------------------------------------ main
def parse_args(argv: Optional[list[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog=APP_NAME + "-gui",
        description="Native desktop shell for PeerForge Adverge.")
    parser.add_argument("--url", help="attach to an already-running engine")
    parser.add_argument("--port", type=int, default=None,
                        help="preferred loopback port (default %d)" % DEFAULT_PORT)
    parser.add_argument("--host", default=DEFAULT_HOST,
                        help="loopback host (default %s)" % DEFAULT_HOST)
    parser.add_argument("--api-key", default=None,
                        help="API key for a sidecar (default: generated)")
    parser.add_argument("--selftest", action="store_true",
                        help="open the window, report readiness, and exit")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the resolved endpoint and interpreters, then exit")
    parser.add_argument("--version", action="store_true")
    return parser.parse_args(argv)


def _fatal(message: str, detail: str = "",
           show_dialog: Optional[bool] = None) -> int:
    """Report a launch failure, with a dialog only when one can exist.

    A headless host used to enter this path too: the message was printed, then
    GTK was imported and asked for a dialog with no display. The refusal must
    stay a message, not a second failure.
    """
    sys.stderr.write(message + "\n")
    if detail:
        sys.stderr.write(detail + "\n")
    if show_dialog is None:
        show_dialog = display_available()
    if not show_dialog:
        return 2
    try:
        _Gdk, _GLib, Gtk, _WebKit2 = _load_gtk()
        _message(Gtk, message, detail)
    except Exception:
        # The message was already printed. A display that cannot open a
        # dialog is exactly the case where a second traceback helps nobody.
        pass
    return 2


def _dry_run(args: argparse.Namespace) -> int:
    """Resolve the same endpoint the window would use, without a display.

    This mirrors the launch decision (attach, free port, or explicit URL) and
    names both interpreters. It starts no process, so it is safe on a server
    and usable in a smoke test.
    """
    if args.url:
        if not is_loopback_url(args.url):
            return _fatal("--url must be a loopback http(s) URL.",
                          show_dialog=False)
        parsed = urllib.parse.urlsplit(args.url)
        origin = base_origin(
            parsed.hostname or DEFAULT_HOST,
            parsed.port or (443 if parsed.scheme == "https" else 80),
            parsed.scheme)
        url, attach = args.url, True
    else:
        port, attach = choose_endpoint(args.host, args.port)
        origin = base_origin(args.host, port)
        url = origin + "/"
    backend = None if attach else resolve_backend_python()
    print("backend=gtk3 url=%s attach=%s" % (url, "yes" if attach else "no"))
    print("gui_python=%s" % sys.executable)
    print("backend_python=%s" % (backend or "not found"))
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    args = parse_args(argv)
    if args.version:
        print("%s 9.10" % APP_TITLE)
        return 0
    if args.dry_run:
        return _dry_run(args)
    if not display_available():
        return _fatal(
            "No graphical display was found.",
            "Set DISPLAY or WAYLAND_DISPLAY to open the native window. "
            "For a server, run `adverge.cli serve` instead.")
    if not is_loopback_url(base_origin(args.host, args.port or DEFAULT_PORT)):
        return _fatal("The native client only connects to a loopback engine.")

    proc: Optional[subprocess.Popen] = None
    try:
        if args.url:
            if not is_loopback_url(args.url):
                return _fatal("--url must be a loopback http(s) URL.")
            parsed = urllib.parse.urlsplit(args.url)
            origin = base_origin(parsed.hostname or DEFAULT_HOST,
                                 parsed.port or (443 if parsed.scheme == "https" else 80),
                                 parsed.scheme)
            url = args.url
        else:
            port, attach = choose_endpoint(args.host, args.port)
            origin = base_origin(args.host, port)
            url = origin + "/"
            if attach:
                print("[native] attaching to the engine on %s" % origin)
            else:
                python = resolve_backend_python()
                if not python:
                    return _fatal(
                        "FastAPI and Uvicorn are not available to the native client.",
                        "Install python3-fastapi and python3-uvicorn, or set "
                        "PEERFORGE_BACKEND_PYTHON to an interpreter that has them.")
                key = args.api_key or secrets.token_urlsafe(24)
                try:
                    proc = start_backend(python, args.host, port, key)
                    wait_for_backend(args.host, port, proc)
                except BackendError as exc:
                    return _fatal("The engine did not start.", str(exc))
                print("[native] engine ready on %s" % origin)

        Gdk, GLib, Gtk, WebKit2 = _load_gtk()
        if args.selftest:
            return _selftest(Gtk, GLib, WebKit2, url, origin,
                             lambda: stop_backend(proc))
        return _native_window(Gtk, Gdk, GLib, WebKit2, url, origin,
                              lambda: stop_backend(proc))
    except NativeDependencyError as exc:
        return _fatal(str(exc))
    except KeyboardInterrupt:
        return 130
    finally:
        stop_backend(proc)


def _selftest(Gtk, GLib, WebKit2, url: str, origin: str, on_close) -> int:
    """Load the shell once and exit. Used by the packaged-client check."""
    manager = WebKit2.WebsiteDataManager.new_ephemeral()
    context = WebKit2.WebContext.new_with_website_data_manager(manager)
    view = WebKit2.WebView.new_with_context(context)
    window = Gtk.Window()
    window.set_title(APP_TITLE + " self-test")
    window.set_default_size(900, 600)
    window.add(view)

    result = {"loaded": False}

    def finished(view_, event):
        if event == WebKit2.LoadEvent.FINISHED and not result["loaded"]:
            result["loaded"] = True
            print("PEERFORGE_NATIVE_READY %s" % url, flush=True)
            GLib.timeout_add(150, Gtk.main_quit)

    def failed(view_, event, uri, error):
        sys.stderr.write("load failed: %s (%s)\n" % (uri, error))
        result["loaded"] = False

    view.connect("load-changed", finished)
    view.connect("load-failed", failed)
    window.connect("destroy", lambda *_: Gtk.main_quit())
    window.show_all()
    view.load_uri(url)
    GLib.timeout_add_seconds(30, Gtk.main_quit)
    Gtk.main()
    on_close()
    return 0 if result["loaded"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
