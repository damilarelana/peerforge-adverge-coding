"""Configuration receipts (Part 317, Part 356).

A receipt proves which configuration a run actually read: the config file's
SHA-256, the allowlisted environment variables that can change behaviour, and
the time of reading. Verification re-reads the file; a changed config is a
mismatch, not a warning.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

from adverge import timeutil
from adverge.security.canonical import sha256_hex
from adverge.security.host_enforcement import ENV_ALLOWLIST, scrub_environment


class ReceiptError(RuntimeError):
    """The receipt is malformed or belongs to another configuration."""


def build(config_path: Path | str, *, environ: Optional[Mapping[str, str]] = None,
          version: str = "9.10") -> Dict[str, Any]:
    path = Path(config_path)
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ReceiptError("config unreadable: %s" % exc) from exc
    return {
        "version": version,
        "ts": timeutil.iso(),
        "config_path": str(path),
        "config_sha256": sha256_hex(raw),
        "env": scrub_environment(environ, allow=ENV_ALLOWLIST),
    }


def from_mapping(config: Mapping[str, Any], *, source: str = "in-memory",
                 environ: Optional[Mapping[str, str]] = None,
                 version: str = "9.10") -> Dict[str, Any]:
    """Receipt for a configuration object that was passed directly."""
    from adverge.security.canonical import canonical_json

    return {
        "version": version,
        "ts": timeutil.iso(),
        "config_path": source,
        "config_sha256": sha256_hex(canonical_json(dict(config))),
        "env": scrub_environment(environ, allow=ENV_ALLOWLIST),
    }


def verify(receipt: Mapping[str, Any], config_path: Path | str, *,
           environ: Optional[Mapping[str, str]] = None) -> Dict[str, Any]:
    reasons = []
    path = Path(config_path)
    try:
        current = sha256_hex(path.read_bytes())
    except OSError as exc:
        return {"ok": False, "reasons": ["config unreadable: %s" % exc]}
    if receipt.get("config_sha256") != current:
        reasons.append("config hash changed since the receipt")
    expected_env = receipt.get("env", {})
    current_env = scrub_environment(environ, allow=ENV_ALLOWLIST)
    for key, value in expected_env.items():
        if current_env.get(key) != value:
            reasons.append("environment changed: %s" % key)
    return {"ok": not reasons, "reasons": reasons,
            "config_sha256": current,
            "matches": receipt.get("config_sha256") == current}


def write(receipt: Mapping[str, Any], path: Path | str) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(dict(receipt), indent=2, sort_keys=True),
                      encoding="utf-8")
    return target


def load(path: Path | str) -> Dict[str, Any]:
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ReceiptError("receipt unreadable: %s" % exc) from exc
    if not isinstance(payload, dict) or "config_sha256" not in payload:
        raise ReceiptError("receipt missing config_sha256")
    return payload