"""Runtime/HTTP hardening from the environment-exposure triage.

Two verified findings, each pinned so it cannot silently come back:

1. ``GET /`` used to serialise the live API key into the served page
   (``window.PF.bootOptions = {apiKey: ...}``), so anyone who could load the
   console could read the key. The page now ships without any key material: a
   browser on this host receives an HttpOnly, SameSite=Strict session cookie
   instead, and the key is compared server-side. Headless clients still send
   ``Authorization: Bearer <key>``.
2. ``serve`` bound whatever host it was given (``--host``/``ADVERGE_HOST``). A
   non-loopback bind is now refused unless ``--allow-remote-bind`` or
   ``ADVERGE_ALLOW_REMOTE_BIND=1`` accepts the exposure, and the refusal names
   the risk. The shipped unit keeps its loopback default.

The units also carry narrow hardening that cannot break the documented write
paths, checked here so a future edit cannot quietly widen the sandbox.

Run: python3 -m pytest -q tests/test_runtime_hardening.py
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



import socket
import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = _repo_root()
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from adverge import cli as cli  # noqa: E402
from gui.backend import main as service  # noqa: E402

FAKE_KEY = "test-console-key-never-in-html"


def _free_port() -> int:
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    return port


@pytest.fixture()
def configured(monkeypatch, tmp_path):
    monkeypatch.setenv("ADVERGE_API_KEY", FAKE_KEY)
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "ledger"))
    monkeypatch.setenv("ADVERGE_SOURCES_DIR", str(tmp_path / "sources"))
    monkeypatch.delenv("ADVERGE_ALLOW_REMOTE_BIND", raising=False)
    service.IDEMPOTENCY.clear()
    service._SESSIONS.clear()
    yield
    service._SESSIONS.clear()


@pytest.fixture()
def browser(configured):
    """A client whose peer address is loopback, like a real browser here."""
    with TestClient(service.app, client=("127.0.0.1", 50123)) as client:
        yield client


@pytest.fixture()
def remote(configured):
    """A client that does not come from this host."""
    with TestClient(service.app, client=("203.0.113.7", 40000)) as client:
        yield client


@pytest.fixture()
def headless(configured):
    with TestClient(service.app) as client:
        yield client


# --------------------------------------------------- 1. no key in the page
def test_key_01_root_page_contains_no_key_material(browser, remote):
    """The triage case, for both a local and a non-local caller."""
    for client in (browser, remote):
        page = client.get("/")
        assert page.status_code == 200
        assert FAKE_KEY not in page.text
        assert "bootOptions" not in page.text
        assert "apiKey" not in page.text
        assert "window.PF.bootOptions" not in page.text


def test_key_02_the_shell_is_still_the_document_on_disk(browser):
    expected = (ROOT / "index.html").read_text(encoding="utf-8")
    assert browser.get("/").text == expected


def test_key_03_a_loopback_browser_gets_a_session_not_the_key(browser):
    response = browser.get("/")
    cookie = response.headers.get("set-cookie", "")
    assert service.SESSION_COOKIE in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=strict" in cookie.lower() or "samesite=strict" in cookie.lower()
    assert FAKE_KEY not in cookie
    # The session authenticates a write route without any Authorization header.
    assert browser.post("/api/v3/run", json={"task_description": "  "}).status_code == 422


def test_key_04_a_remote_request_gets_no_console_session(remote, headless):
    """Only loopback clients receive the cookie; bind refusal is the other half."""
    for client in (remote, headless):
        response = client.get("/")
        assert "set-cookie" not in {name.lower() for name in response.headers}
        assert response.status_code == 200
    # No cookie means the API is still fail-closed for that client.
    assert headless.post("/api/v3/run",
                         json={"task_description": "x"}).status_code == 401


def test_key_05_headless_bearer_auth_is_unchanged(headless):
    response = headless.post("/api/v3/run", json={"task_description": "  "},
                             headers={"Authorization": "Bearer %s" % FAKE_KEY})
    assert response.status_code == 422
    assert headless.post("/api/v3/run", json={"task_description": "x"},
                         headers={"Authorization": "Bearer wrong"}).status_code == 401


def test_key_06_an_expired_session_is_refused(browser):
    browser.get("/")
    token = next(iter(service._SESSIONS))
    service._SESSIONS[token] = 0.0
    assert browser.post("/api/v3/run",
                        json={"task_description": "x"}).status_code == 401


# --------------------------------------------------------- 2. bind refusal
class _FakeUvicorn(types.ModuleType):
    def __init__(self):
        super().__init__("uvicorn")
        self.calls = []

    def run(self, app, host, port, reload):
        self.calls.append({"app": app, "host": host, "port": port, "reload": reload})


@pytest.fixture()
def fake_uvicorn(monkeypatch):
    fake = _FakeUvicorn()
    monkeypatch.setitem(sys.modules, "uvicorn", fake)
    monkeypatch.delenv("ADVERGE_ALLOW_REMOTE_BIND", raising=False)
    return fake


def test_bind_01_loopback_is_the_allowed_default(fake_uvicorn):
    assert cli.remote_bind_allowed("localhost")
    assert cli.remote_bind_allowed("127.0.0.1")
    assert cli.remote_bind_allowed("::1")
    assert not cli.remote_bind_allowed("0.0.0.0")
    assert not cli.remote_bind_allowed("203.0.113.7")


def test_bind_02_serve_refuses_public_without_opt_in(fake_uvicorn, capsys):
    assert cli._serve("0.0.0.0", _free_port(), False) == 2
    assert fake_uvicorn.calls == []
    err = capsys.readouterr().err
    assert "risk" in err
    assert "--allow-remote-bind" in err
    assert cli.ALLOW_REMOTE_BIND_ENV in err


def test_bind_03_both_opt_ins_start_the_daemon(fake_uvicorn, monkeypatch):
    port = _free_port()
    assert cli._serve("0.0.0.0", port, False, allow_remote_bind=True) == 0
    assert fake_uvicorn.calls[0]["host"] == "0.0.0.0"
    fake_uvicorn.calls.clear()
    # The flag is one opt-in; the environment variable is the other, so a unit
    # can move the bind without editing ExecStart and still say so explicitly.
    monkeypatch.setenv("ADVERGE_HOST", "0.0.0.0")
    monkeypatch.setenv(cli.ALLOW_REMOTE_BIND_ENV, "1")
    assert cli._serve(None, port, False) == 0
    assert fake_uvicorn.calls[0]["host"] == "0.0.0.0"


def test_bind_04_env_host_is_also_guarded(fake_uvicorn, monkeypatch, capsys):
    monkeypatch.setenv("ADVERGE_HOST", "0.0.0.0")
    assert cli._serve(None, _free_port(), False) == 2
    assert fake_uvicorn.calls == []
    assert "risk" in capsys.readouterr().err


def test_bind_05_loopback_still_starts(fake_uvicorn):
    assert cli._serve("127.0.0.1", _free_port(), False) == 0
    assert fake_uvicorn.calls[0]["host"] == "127.0.0.1"


# --------------------------------------------------------- 3. unit files
INSTALLER = ROOT / "deploy" / "install-service.sh"
UNIT = ROOT / "deploy" / "peerforge.service"

HARDENING_DIRECTIVES = (
    "NoNewPrivileges=yes",
    "PrivateTmp=yes",
    "ProtectHome=read-only",
    "ProtectKernelTunables=yes",
    "ProtectKernelModules=yes",
    "ProtectControlGroups=yes",
    "ProtectClock=yes",
    "ProtectHostname=yes",
    "RestrictNamespaces=yes",
    "RestrictRealtime=yes",
    "RestrictSUIDSGID=yes",
    "LockPersonality=yes",
    "SystemCallArchitectures=native",
    "UMask=0077",
)


def test_unit_01_narrow_hardening_is_present():
    text = UNIT.read_text(encoding="utf-8")
    missing = [directive for directive in HARDENING_DIRECTIVES
               if directive not in text]
    assert missing == []


def test_unit_02_strict_protection_names_every_write_path():
    """`ProtectSystem=strict` is only safe with the writes it needs allowed."""
    text = UNIT.read_text(encoding="utf-8")
    assert "ProtectSystem=strict" in text
    for path in ("/tasks", "/ledger", "/adverge/knowledge", "/adverge/memory"):
        assert "ReadWritePaths=/opt/peerforge-adverge-coding%s" % path in text


def test_unit_03_the_shipped_bind_is_loopback():
    text = UNIT.read_text(encoding="utf-8")
    assert "Environment=ADVERGE_HOST=127.0.0.1" in text
    assert "-m adverge.cli serve --host ${ADVERGE_HOST}" in text


def test_installer_refuses_a_public_host_and_accepts_the_opt_in(tmp_path):
    port = str(_free_port())
    refused = subprocess.run(
        [str(INSTALLER), "--print-unit", "--port", port, "--host", "0.0.0.0"],
        capture_output=True, text=True, timeout=60)
    assert refused.returncode == 2
    assert "risk" in refused.stderr
    assert "--allow-remote-bind" in refused.stderr

    allowed = subprocess.run(
        [str(INSTALLER), "--print-unit", "--port", port, "--host", "0.0.0.0",
         "--allow-remote-bind"],
        capture_output=True, text=True, timeout=60)
    assert allowed.returncode == 0, allowed.stderr
    assert "Environment=ADVERGE_HOST=0.0.0.0" in allowed.stdout
    assert "\nEnvironment=ADVERGE_ALLOW_REMOTE_BIND=1" in allowed.stdout

    loopback = subprocess.run(
        [str(INSTALLER), "--print-unit", "--port", port],
        capture_output=True, text=True, timeout=60)
    assert loopback.returncode == 0, loopback.stderr
    assert "Environment=ADVERGE_HOST=127.0.0.1" in loopback.stdout
    assert "\nEnvironment=ADVERGE_ALLOW_REMOTE_BIND=1" not in loopback.stdout


def test_systemd_can_parse_the_unit():
    probe = subprocess.run(["sh", "-c", "command -v systemd-analyze"],
                           capture_output=True, text=True)
    if probe.returncode != 0:
        pytest.skip("systemd-analyze is not installed")
    result = subprocess.run(["systemd-analyze", "verify", str(UNIT)],
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stderr
