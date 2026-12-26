"""Guard the API stack the tests are written against.

Fourteen provider tests open a `starlette.testclient.TestClient`. starlette
below 0.40 hands its ASGI app straight to `httpx.Client(app=...)`, a keyword
httpx removed in 0.28; the symptom is fourteen identical
`TypeError: Client.__init__() got an unexpected keyword argument 'app'`
tracebacks that look like broken tests rather than a mismatched interpreter.

`requirements.txt` pins fastapi==0.136.1 and starlette==0.52.1, and
`requirements-dev.txt` pins httpx==0.28.1, so a correct environment never
reaches this. When a wrong one does, say so once and stop.
"""

from __future__ import annotations

import pytest


def pytest_configure(config):
    import pytest

    def _pair(name):
        try:
            module = __import__(name)
        except ImportError:  # pragma: no cover - the import error is its own report
            raise pytest.UsageError(
                "%s is not installed; run: pip install -r requirements-dev.txt" % name
            )
        parts = []
        for piece in str(getattr(module, "__version__", "0")).split(".")[:2]:
            digits = "".join(ch for ch in piece if ch.isdigit())
            parts.append(int(digits) if digits else 0)
        return tuple(parts)

    starlette_major, starlette_minor = _pair("starlette")
    httpx_major, httpx_minor = _pair("httpx")

    if starlette_major == 0 and starlette_minor < 40 and (httpx_major, httpx_minor) >= (0, 28):
        raise pytest.UsageError(
            "incompatible test stack: starlette %s with httpx %s. starlette < 0.40 "
            "passes `app=` to httpx.Client, which httpx >= 0.28 rejects. Install the "
            "pinned pair (requirements-dev.txt: starlette==0.52.1, httpx==0.28.1)."
            % (".".join(map(str, _pair("starlette"))), ".".join(map(str, _pair("httpx"))))
        )


@pytest.fixture(autouse=True)
def _disable_adversarial_auto_gate(monkeypatch):
    """Suite runs never make live critic calls from pipeline completion."""
    monkeypatch.setenv("ADVERGE_ADVERSARIAL_AUTO", "0")


@pytest.fixture(autouse=True)
def _isolate_provider_state(tmp_path, monkeypatch):
    """PART 481: the provider seam's default is the user's config home.

    A suite that let it resolve for real would write `credentials.json` into
    ~/.config/peerforge/state on the machine running the tests. Tests that assert
    the default delete this variable; every other test gets a tmp directory.
    """
    monkeypatch.setenv("ADVERGE_STATE_DIR", str(tmp_path / "provider_state"))


# --- application/checkout import bootstrap ----------------------------------
# pytest prepends the first parent without `__init__.py` (this directory), so
# the application root and the checkout root must be added explicitly. Nothing
# is written to disk and no compatibility link is created: the suite runs from
# the application root, where every historical name is a real directory.
import os as _rt_os
import sys as _rt_sys
from pathlib import Path as _RtPath

import os

# The local prompt classifier is exercised with monkeypatched
# decision models; the suite must not depend on a host Ollama.
os.environ.setdefault("PEERFORGE_QUERY_UNDERSTANDING", "off")

_RT_APP = _RtPath(__file__).resolve().parents[1]        # development/code
_RT_CHECKOUT = _RT_APP.parents[1]                       # repository root
for _rt_entry in (_RT_CHECKOUT, _RT_APP):
    if str(_rt_entry) not in _rt_sys.path:
        _rt_sys.path.insert(0, str(_rt_entry))
_rt_os.environ["PYTHONPATH"] = _rt_os.pathsep.join(dict.fromkeys(
    [str(_RT_APP), str(_RT_CHECKOUT)]
    + [p for p in _rt_os.environ.get("PYTHONPATH", "").split(_rt_os.pathsep) if p]
))
# --- end import bootstrap ---------------------------------------------------
