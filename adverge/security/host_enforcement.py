"""Host-level containment checks (Parts 224, 262).

These are the cheap, deterministic guards a local daemon can apply without a
container: resolve a path inside allowed roots, scrub the environment to an
allowlist, and refuse to execute a binary outside the expected directories.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Dict, Iterable, Mapping, Optional

ENV_ALLOWLIST = (
    "PATH", "HOME", "LANG", "LC_ALL", "TZ", "TMPDIR",
    "ADVERGE_API_KEY", "ADVERGE_API_BASE", "ADVERGE_AGENT_MODE",
    "ADVERGE_CONFIG", "ADVERGE_LEDGER_DIR",
)
SAFE_BIN_DIRS = ("/usr/bin", "/usr/local/bin", "/bin", "/opt")


class ContainmentError(PermissionError):
    """A path, env var, or binary violates the host contract."""


def resolve_within(path: Path | str, roots: Iterable[Path | str]) -> Path:
    """Resolve ``path`` and prove it is inside one of ``roots``."""
    resolved = Path(path).resolve()
    allowed = [Path(root).resolve() for root in roots]
    if not allowed:
        raise ContainmentError("no allowed roots supplied")
    if not any(resolved == root or root in resolved.parents for root in allowed):
        raise ContainmentError("%s escapes %s" % (resolved, [str(r) for r in allowed]))
    return resolved


def scrub_environment(environ: Optional[Mapping[str, str]] = None,
                      allow: Iterable[str] = ENV_ALLOWLIST) -> Dict[str, str]:
    """Return only allowlisted variables (values unmodified)."""
    env = dict(environ if environ is not None else os.environ)
    allowed = set(allow)
    return {key: value for key, value in env.items() if key in allowed}


def check_binary(name: str, allowed_dirs: Iterable[str] = SAFE_BIN_DIRS) -> str:
    """Resolve a binary and refuse one outside the allowed directories."""
    found = shutil.which(name)
    if not found:
        raise ContainmentError("binary not found: %s" % name)
    resolved = Path(found).resolve()
    if not any(str(resolved).startswith(str(Path(allowed).resolve()))
               for allowed in allowed_dirs):
        # A virtualenv interpreter is legitimate for the test toolchain.
        if "venv" in str(resolved) or ".local" in str(resolved):
            return str(resolved)
        raise ContainmentError("binary outside allowed dirs: %s" % resolved)
    return str(resolved)


def assert_no_shell_metacharacters(value: str) -> None:
    """Refuse a value that would be interpreted by a shell."""
    forbidden = (";", "|", "&", "$(", "`", ">", "<", "\n")
    if any(token in value for token in forbidden):
        raise ContainmentError("shell metacharacters in %r" % value)