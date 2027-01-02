"""Role resolution for the fixed-role modes (Part 2)."""
from __future__ import annotations

from typing import Any, Dict, Mapping


def config_role(config: Mapping[str, Any], mode: str, role: str,
                default: str | None = None) -> str | None:
    modes = config.get("modes", {}) if isinstance(config, Mapping) else {}
    cfg = modes.get(mode, {}) if isinstance(modes, dict) else {}
    roles = cfg.get("roles", {}) if isinstance(cfg, dict) else {}
    return roles.get(role) or cfg.get(role) or default


def session_role(session_config: Mapping[str, Any], role: str) -> str | None:
    roles = session_config.get("roles") or {}
    return roles.get(role) or session_config.get(role)


def resolve(config: Mapping[str, Any], session_config: Mapping[str, Any],
            mode: str, role: str, default: str | None = None) -> str | None:
    """Session role wins over config role, which wins over the default."""
    return (session_role(session_config, role)
            or config_role(config, mode, role, default))