"""Designer/owner workspace binding (shared PeerForge contract).

The binding is a small, local file outside every checkout::

    ${XDG_CONFIG_HOME:-~/.config}/peerforge/workspace.json

with schema ``peerforge-workspace/1``, mode ``design`` or ``user``, and an
absolute ``design_workspace`` path when design mode is active.  A design
workspace is valid only when it is an absolute directory that exists, is
writable and contains the tracked marker ``.peerforge-workspace.json``.

Precedence is one-shot CLI override (``--workspace``) > config mode=design >
default user mode.  An invalid path always raises :class:`WorkspaceError`
naming the path; it never silently falls back to user mode.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

SCHEMA = "peerforge-workspace/1"
WORKSPACE_SCHEMA = SCHEMA
MARKER_NAME = ".peerforge-workspace.json"
MARKER = MARKER_NAME
MODE_DESIGN = "design"
MODE_USER = "user"
MODES = (MODE_DESIGN, MODE_USER)
WORKSPACE_ENV = "ADVERGE_WORKSPACE"
CONFIG_DIR_NAME = "peerforge"
CONFIG_FILE_NAME = "workspace.json"


class WorkspaceError(ValueError):
    """Explicit workspace validation or configuration error (never a fallback)."""

    code = "WORKSPACE_INVALID"

    def __init__(self, message: str, path: Any = None, code: str = ""):
        super().__init__(message)
        self.path = None if path is None else str(path)
        if code:
            self.code = code


def config_home() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME", "").strip()
    return Path(base).expanduser() if base else Path.home() / ".config"


def workspace_config_path() -> Path:
    """Resolve ``${XDG_CONFIG_HOME:-~/.config}/peerforge/workspace.json``."""
    return config_home() / CONFIG_DIR_NAME / CONFIG_FILE_NAME


#: Alias used by callers that prefer the shorter name.
config_path = workspace_config_path


def state_home() -> Path:
    base = os.environ.get("XDG_STATE_HOME", "").strip()
    return Path(base).expanduser() if base else Path.home() / ".local" / "state"


def default_user_state_root() -> Path:
    """The private user/native state root for this product."""
    return state_home() / "peerforge-adverge-coding"


def _iso_now() -> str:
    return (dt.datetime.now(dt.timezone.utc)
            .replace(microsecond=0).isoformat().replace("+00:00", "Z"))


def _writable_probe(directory: Path) -> bool:
    """Prove a directory accepts a file without leaving anything behind."""
    try:
        fd, name = tempfile.mkstemp(prefix=".peerforge-write-probe-",
                                    dir=str(directory))
    except OSError:
        return False
    try:
        os.close(fd)
    finally:
        try:
            os.unlink(name)
        except OSError:
            pass
    return True


def validate_workspace_path(path: Any) -> Path:
    """Validate an explicit workspace path or raise :class:`WorkspaceError`.

    The checks are deliberately strict and ordered: absolute, exists, directory,
    marker, writable.  Every failure names the offending path.
    """
    raw = "" if path is None else str(path)
    display = raw if raw.strip() else "<empty>"
    if not raw.strip():
        raise WorkspaceError(
            "workspace path is required (got an empty path)", raw)
    candidate = Path(raw)
    if not candidate.is_absolute():
        raise WorkspaceError(
            "invalid workspace path %s: must be absolute" % display, raw)
    if not candidate.exists():
        raise WorkspaceError(
            "invalid workspace path %s: does not exist" % display, raw)
    if not candidate.is_dir():
        raise WorkspaceError(
            "invalid workspace path %s: not a directory" % display, raw)
    if not (candidate / MARKER_NAME).is_file():
        raise WorkspaceError(
            "invalid workspace path %s: missing marker %s"
            % (display, MARKER_NAME), raw)
    if (not os.access(candidate, os.W_OK | os.X_OK)
            or not _writable_probe(candidate)):
        raise WorkspaceError(
            "workspace path %s is not writable" % display, raw)
    return candidate


#: Convenience aliases for callers and tests.
validate_path = validate_workspace_path
validate_workspace = validate_workspace_path


def _validate_config_data(data: Any, target: Path) -> Dict[str, Any]:
    if not isinstance(data, dict):
        raise WorkspaceError(
            "workspace config %s is not a JSON object" % target, target,
            code="WORKSPACE_CONFIG_INVALID")
    if data.get("schema") != SCHEMA:
        raise WorkspaceError(
            "workspace config %s has unsupported schema %r (expected %s)"
            % (target, data.get("schema"), SCHEMA), target,
            code="WORKSPACE_CONFIG_INVALID")
    mode = data.get("mode")
    if mode not in MODES:
        raise WorkspaceError(
            "workspace config %s has invalid mode %r (expected design or user)"
            % (target, mode), target, code="WORKSPACE_CONFIG_INVALID")
    design = data.get("design_workspace")
    if mode == MODE_DESIGN:
        if not isinstance(design, str) or not design.strip():
            raise WorkspaceError(
                "workspace config %s: mode design requires design_workspace"
                % target, target, code="WORKSPACE_CONFIG_INVALID")
        if not Path(design).is_absolute():
            raise WorkspaceError(
                "workspace config %s: design_workspace %s must be absolute"
                % (target, design), design, code="WORKSPACE_CONFIG_INVALID")
    elif design is not None and not isinstance(design, str):
        raise WorkspaceError(
            "workspace config %s: design_workspace must be a string"
            % target, target, code="WORKSPACE_CONFIG_INVALID")
    return data


def load_config(path: Optional[os.PathLike | str] = None) -> Optional[Dict[str, Any]]:
    """Read and validate ``workspace.json``; return None when it does not exist.

    An existing but unreadable or malformed file raises :class:`WorkspaceError`
    so a broken binding is never mistaken for user mode.
    """
    target = (Path(path).expanduser() if path is not None
              else workspace_config_path())
    try:
        text = target.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise WorkspaceError(
            "workspace config %s is unreadable: %s" % (target, exc), target,
            code="WORKSPACE_CONFIG_INVALID") from exc
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise WorkspaceError(
            "workspace config %s is invalid JSON: %s" % (target, exc), target,
            code="WORKSPACE_CONFIG_INVALID") from exc
    return _validate_config_data(data, target)


#: Alias used by callers that prefer the shorter read name.
read_config = load_config


def _atomic_write(target: Path, payload: Dict[str, Any]) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd: Optional[int] = None
    tmp_name: Optional[str] = None
    try:
        fd, tmp_name = tempfile.mkstemp(
            prefix="." + target.name + ".", suffix=".tmp",
            dir=str(target.parent))
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            fd = None
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, target)
        tmp_name = None
        os.chmod(target, 0o600)
    finally:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                pass
        if tmp_name is not None:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


def write_config(mode: str, design_workspace: Optional[os.PathLike | str] = None,
                 path: Optional[os.PathLike | str] = None,
                 *, config_file: Optional[os.PathLike | str] = None) -> Dict[str, Any]:
    """Atomically write the binding (mode 0600).  Returns the written payload.

    ``mode="design"`` validates ``design_workspace`` first.  ``mode="user"``
    clears the active design mode and leaves the corpus untouched.
    """
    if mode not in MODES:
        raise WorkspaceError(
            "workspace mode must be design or user (got %r)" % (mode,))
    target = Path(config_file).expanduser() if config_file is not None else (
        Path(path).expanduser() if path is not None else workspace_config_path())
    if mode == MODE_DESIGN:
        validated = validate_workspace_path(design_workspace)
        payload = {
            "schema": SCHEMA,
            "mode": MODE_DESIGN,
            "design_workspace": str(validated),
            "updated_at": _iso_now(),
        }
    else:
        payload = {
            "schema": SCHEMA,
            "mode": MODE_USER,
            "design_workspace": "",
            "updated_at": _iso_now(),
        }
    _atomic_write(target, payload)
    return payload


def open_design_workspace(design_workspace: os.PathLike | str,
                          *, config_file: Optional[os.PathLike | str] = None) -> Dict[str, Any]:
    """Validate a design workspace and persist mode=design atomically."""
    return write_config(MODE_DESIGN, design_workspace, config_file=config_file)


def switch_to_user(*, config_file: Optional[os.PathLike | str] = None) -> Dict[str, Any]:
    """Persist mode=user without touching the design workspace corpus."""
    return write_config(MODE_USER, config_file=config_file)


@dataclass(frozen=True)
class WorkspaceBinding:
    mode: str
    design_workspace: Optional[Path]
    source: str
    config_path: Path
    updated_at: str = ""

    @property
    def active_design(self) -> bool:
        return self.mode == MODE_DESIGN and self.design_workspace is not None

    def curated_root(self, user_root: os.PathLike | str) -> Path:
        if self.active_design and self.design_workspace is not None:
            return self.design_workspace / "sources"
        return Path(user_root)

    def as_dict(self, *, user_root: Optional[os.PathLike | str] = None,
                active_path: Optional[os.PathLike | str] = None) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "schema": SCHEMA,
            "mode": self.mode,
            "design_workspace": (str(self.design_workspace)
                                 if self.design_workspace else ""),
            "source": self.source,
            "config_path": str(self.config_path),
            "updated_at": self.updated_at,
            "marker": MARKER_NAME,
        }
        if user_root is not None:
            payload["user_root"] = str(user_root)
        if active_path is not None:
            payload["active_path"] = str(active_path)
        return payload


def resolve_workspace(cli_workspace: Optional[os.PathLike | str] = None,
                      *, config_file: Optional[os.PathLike | str] = None,
                      env: Optional[Mapping[str, str]] = None) -> WorkspaceBinding:
    """Resolve the active binding: CLI/env override > config mode=design > user.

    A CLI/env override is one-shot and never written to ``workspace.json``.
    """
    environment = os.environ if env is None else env
    explicit: Optional[Any] = cli_workspace
    if explicit is None:
        env_value = str(environment.get(WORKSPACE_ENV, "") or "").strip()
        if env_value:
            explicit = env_value
    target = (Path(config_file).expanduser() if config_file is not None
              else workspace_config_path())
    if explicit is not None and str(explicit).strip() != "":
        validated = validate_workspace_path(explicit)
        return WorkspaceBinding(MODE_DESIGN, validated, "cli", target)
    data = load_config(target)
    if data is not None and data.get("mode") == MODE_DESIGN:
        validated = validate_workspace_path(data.get("design_workspace"))
        return WorkspaceBinding(MODE_DESIGN, validated, "config", target,
                                str(data.get("updated_at") or ""))
    return WorkspaceBinding(
        MODE_USER, None, "config" if data is not None else "default",
        target, str((data or {}).get("updated_at") or ""))


#: Short alias.
resolve = resolve_workspace
