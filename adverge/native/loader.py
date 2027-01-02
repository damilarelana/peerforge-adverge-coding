#!/usr/bin/env python3
# adverge/native/loader.py — Part 365 §365.8.2
"""Native library loader. Fail-open by construction: pure-Python twins always exist.

Contract (Part 365 §365.6.3):
  ABI-2  the version symbol is called before any other symbol;
  ABI-9  the library is loaded with ctypes.CDLL so the GIL is released per call;
  ABI-3  buffers are freed by envelope.read();
  no library is ever loaded twice, and a refused library is refused for the process.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import logging
import os
import platform
import sys
from pathlib import Path
from typing import Dict, Optional

logger = logging.getLogger("adverge.native")

EXPECTED_ABI = 1
CRATES = ("trace", "canon", "graph", "pattern", "embed", "spawn", "stream")
DIST = Path("native/dist")
MANIFEST = Path(__file__).parent / "manifest.json"

_LOADED: Dict[str, Optional[ctypes.CDLL]] = {}
_REFUSED: Dict[str, str] = {}


def enabled() -> bool:
    """ABI-relevant switch. PEERFORGE_NATIVE=0 disables every native call.

    Part 215 INV (HAB-32) requires PEERFORGE_NATIVE=0 NOT to disable any Part 215
    feature; Part 215 is pure Python, so this function only governs Part 365.
    """
    return os.environ.get("PEERFORGE_NATIVE", "1").strip().lower() not in ("0", "false", "no", "")


def _ext() -> str:
    if sys.platform.startswith("linux"):
        return ".so"
    if sys.platform == "darwin":
        return ".dylib"
    return ".dll"


def _library_path(crate: str) -> Path:
    return DIST / ("libpeerforge_%s%s" % (crate, _ext()))


def _pins() -> Dict[str, str]:
    try:
        return json.loads(MANIFEST.read_text()).get("artifacts", {})
    except (OSError, ValueError):
        return {}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def get(crate: str) -> Optional[ctypes.CDLL]:
    """Return a loaded, verified library, or None. Never raises for unavailability."""
    if crate in _LOADED:
        return _LOADED[crate]
    if not enabled():
        _REFUSED[crate] = "disabled-by-env"
        _LOADED[crate] = None
        _record("ML_NATIVE_UNAVAILABLE", crate, str(_library_path(crate)))
        return None
    path = _library_path(crate)
    if not path.exists():
        _REFUSED[crate] = "missing-artifact"
        _LOADED[crate] = None
        _record("ML_NATIVE_UNAVAILABLE", crate, str(path))
        return None
    pinned = _pins().get(str(path))
    if pinned is not None and _sha256(path) != pinned:
        # ML_SHA_MISMATCH is a contract violation: refuse AND surface it.
        _REFUSED[crate] = "sha256-mismatch"
        _LOADED[crate] = None
        logger.error("event=native_refused crate=%s code=ML_SHA_MISMATCH", crate)
        _record("ML_SHA_MISMATCH", crate, str(path))
        return None
    try:
        # CDLL, never PyDLL: the GIL must be released for the duration of each call.
        library = ctypes.CDLL(str(path))
    except OSError as exc:
        _REFUSED[crate] = "dlopen-failed"
        _LOADED[crate] = None
        logger.warning("event=native_fallback crate=%s reason=dlopen %s", crate, exc)
        _record("ML_NATIVE_UNAVAILABLE", crate, str(path))
        return None
    # ABI-2: the version handshake is mandatory and precedes every other symbol use.
    version_fn = getattr(library, "peerforge_abi_version_%s" % crate, None)
    if version_fn is None:
        _REFUSED[crate] = "no-version-symbol"
        _LOADED[crate] = None
        logger.error("event=native_refused crate=%s code=ML_ABI_MISMATCH", crate)
        _record("ML_ABI_MISMATCH", crate, str(path))
        return None
    if int(version_fn()) != EXPECTED_ABI:
        _REFUSED[crate] = "abi-mismatch"
        _LOADED[crate] = None
        logger.error("event=native_refused crate=%s code=ML_ABI_MISMATCH", crate)
        _record("ML_ABI_MISMATCH", crate, str(path))
        return None
    _LOADED[crate] = library
    logger.info("event=native_loaded crate=%s sha256=%s", crate, _sha256(path))
    _record("ML_OK", crate, str(path))
    return library


def refused() -> Dict[str, str]:
    """Reason per crate. `doctor --native` reads this; nothing else should."""
    return dict(_REFUSED)


def host_fingerprint() -> Dict[str, str]:
    return {"platform": sys.platform, "machine": platform.machine(),
            "python": ".".join(map(str, sys.version_info[:3]))}


def _record(code: str, crate: str, path: str) -> None:
    """One discovery-log line per load decision (Part 365 INV-5386). Never raises."""
    try:
        from adverge.governance.discovery_log import DiscoveryLog
        DiscoveryLog().record(
            "%s %s" % (crate, code),
            actor="adverge.native.loader",
            evidence=json.dumps(
                {"crate": crate, "artifact": path, "abi": EXPECTED_ABI,
                 **host_fingerprint()},
                sort_keys=True,
            ),
        )
    except Exception:                       # discovery log absent must never break a load
        pass


def status() -> Dict[str, object]:
    """Full native status for `doctor --native`."""
    pins = _pins()
    rows = {}
    for crate in CRATES:
        path = _library_path(crate)
        rows[crate] = {
            "artifact": str(path),
            "present": path.exists(),
            "pinned": str(path) in pins,
            "loaded": _LOADED.get(crate) is not None,
            "refused_reason": _REFUSED.get(crate),
        }
    for binary in ("pf-cli", "pf-stream", "pf-matrix"):
        path = DIST / binary
        rows[binary] = {"artifact": str(path), "present": path.exists(),
                        "pinned": str(path) in pins, "loaded": None, "refused_reason": None}
    return {"enabled": enabled(), "expected_abi": EXPECTED_ABI, "dist": str(DIST), "artifacts": rows}


def verify_artifacts() -> Dict[str, object]:
    """SHA-256 verification for `scripts/verify_native.py`. Fail-closed: exit non-zero."""
    report: Dict[str, object] = {"ok": True, "checked": 0, "failed": []}
    for rel, expected in _pins().items():
        path = Path(rel)
        if not path.exists():
            report["ok"] = False
            report["failed"].append({"path": rel, "reason": "missing"})
            continue
        report["checked"] += 1
        actual = _sha256(path)
        if actual != expected:
            report["ok"] = False
            report["failed"].append({"path": rel, "reason": "sha256-mismatch",
                                     "expected": expected, "actual": actual})
    return report
