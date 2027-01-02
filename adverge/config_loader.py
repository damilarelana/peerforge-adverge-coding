"""Root configuration loader (Part 6, §6.3, Part 356 §356.4).

Contract:

* Human-owned configuration is read-only to the runtime and re-read at the
  start of every run.
* A required file that cannot be read stops the run with
  ``PREFERENCES_UNREADABLE``. It is never replaced by built-in defaults.
* A default is applied only when a key is *absent* from a file that was read.
* ``session_config`` overrides use a deep merge: nested dicts merge, scalars and
  lists replace, ``None`` deletes.
* Unknown top-level keys are rejected (``UNKNOWN_EXTENSION_KEY``); the allowed
  set is the root schema plus the declared extension blocks.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any, Dict, Iterable, Mapping, Optional

from adverge.obs.contracts import PreferencesUnreadable
from adverge.modes.aliases import normalize_mode

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parent
DEFAULT_CONFIG_PATH = PACKAGE_DIR / "config.json"

# Part 6 root keys + §6.1 / §6.x / Part 70 / Part 141 extension blocks.
ROOT_KEYS = {
    "schema_version", "mode", "modes", "agents", "meta", "sanity_check",
    "service", "deployment", "inputs", "explainer", "formal_proof",
    "property_canary", "critique_validator", "oscillation_detector",
    "complexity_router", "programmatic_harness", "runtime_harness_adaptation",
    "subagent_persistence", "goal_based_evaluation", "context_compression",
    "context_compression_training", "memory_management_agent", "memory_tool_set",
    # §6.1 extension blocks
    "health_checks", "counterexample", "peak_hours_robustness",
    "discovery_sources", "gea_exploration", "mda_arc_hda", "argus_missions",
    "avo_state", "readability_gate", "skill_evaluator", "swarm_workflow",
    "trace_maze", "modularity_contracts", "inference_scaling", "endurance_mode",
    "dynamic_agent_selection", "performance_profiles",
    # v7.x additive blocks
    "routing_overrides", "language_guidelines", "editorial_diagrams",
    "wiki_integration", "archify", "memory_optimization", "explore_phase",
    "context_field",
    "promote_phase", "api_key", "adaptive_routing", "peak_hours",
    "decision_layer", "jev", "security", "performance", "observability",
    "rsi", "sources", "ui", "limits", "features", "retrieval",
    # Domain routing (the deterministic task-kind preflight and the route
    # record it writes). Declared here so the config contract stays closed.
    "task_kind", "task_kind_preflight",
    # The local prompt classifier and its floor.
    "query_understanding",
}

DEFAULTS: Dict[str, Any] = {
    "schema_version": "6.5",
    "mode": "swarm_convergence",
    "modes": {},
    "agents": [],
    "meta": {},
    "service": {"host": "localhost", "port": 8765, "workers": 1,
                "timeout_keep_alive": 30},
    "deployment": {"profile": "standard", "max_concurrent_agents": 4},
    "inputs": {"max_file_size_mb": 10, "storage_dir": "tasks"},
    "formal_proof": {"enabled": False, "provers": ["rocq4all"]},
    "property_canary": {"enabled": True, "required": False, "seed": 42},
    "complexity_router": {"enabled": True,
                          "bands": {"low": 3, "medium": 8, "high": 15},
                          "mode_map": {"low": "swarm_solo", "medium": "swarm_convergence",
                                       "high": "swarm_sidekick"}},
}


class ConfigError(ValueError):
    """A configuration file was read but violates the schema."""

    code = "CONFIG_INVALID"

    def __init__(self, message: str, code: str = ""):
        super().__init__(message)
        self.code = code or self.code


def _writable_config_overlay() -> Path:
    """Seed a writable copy of the packaged config under the user state root.

    The installed application tree is read-only, while the agent-plan editor
    writes ``modes.<mode>``. A checkout keeps writing its tracked config; an
    installed copy uses ``$ADVERGE_STATE_DIR/config.json`` (or the user state
    root) and seeds it once from the packaged default.
    """
    state = os.environ.get("ADVERGE_STATE_DIR", "").strip()
    if state:
        root = Path(state).expanduser()
    else:
        base = os.environ.get("XDG_STATE_HOME", "").strip()
        root = ((Path(base).expanduser() if base else Path.home() / ".local" / "state")
                / "peerforge" / "adverge-coding")
    overlay = root / "config.json"
    if overlay.is_file():
        return overlay
    try:
        root.mkdir(parents=True, exist_ok=True)
        tmp = overlay.with_name(".config.json.%d.tmp" % os.getpid())
        tmp.write_bytes(DEFAULT_CONFIG_PATH.read_bytes())
        os.chmod(tmp, 0o600)
        os.replace(tmp, overlay)
    except OSError:
        return DEFAULT_CONFIG_PATH
    return overlay


def config_path(explicit: Optional[os.PathLike | str] = None) -> Path:
    """Resolve the active config file: explicit > $ADVERGE_CONFIG > package.

    When the packaged file is read-only (installed .deb), resolve the user's
    seeded writable overlay instead so Settings and Agent plan saves work.
    """
    if explicit is not None:
        return Path(explicit)
    env = os.environ.get("ADVERGE_CONFIG")
    if env:
        return Path(env)
    default = DEFAULT_CONFIG_PATH
    writable = False
    try:
        writable = os.access(default, os.W_OK) or os.access(default.parent, os.W_OK)
    except OSError:
        writable = False
    return default if writable else _writable_config_overlay()


def load_global_config(path: Optional[os.PathLike | str] = None,
                       *, apply_defaults: bool = True) -> Dict[str, Any]:
    """Read the root config; fail closed when the file is unreadable.

    Raises ``PreferencesUnreadable`` (status ``PREFERENCES_UNREADABLE``) when a
    required file cannot be read or parsed — never a silent default tree.
    """
    target = config_path(path)
    data = _read_json(target)
    # Legacy mode spellings stay readable forever. This normalises the
    # in-memory view only; the file on disk is never rewritten here.
    if isinstance(data.get("modes"), Mapping):
        data["modes"] = {normalize_mode(key): value
                         for key, value in data["modes"].items()}
    if data.get("mode"):
        data["mode"] = normalize_mode(data["mode"])
    if apply_defaults:
        merged = copy.deepcopy(DEFAULTS)
        merged.update(data)
        data = merged
    validate_retrieval(data)
    return data


def validate_retrieval(config: Mapping[str, Any]) -> None:
    """Validate the additive `retrieval` block (Part 361 §361.8).

    A misconfigured target metric or a profile whose weights do not sum to 1 is
    a configuration error: it fails at load, naming the field, instead of
    producing a run that silently measures nothing.
    """
    block = config.get("retrieval")
    if block is None:
        return
    if not isinstance(block, Mapping):
        raise ConfigError("retrieval must be an object", code="RETRIEVAL_INVALID")
    target = block.get("target_metric") or {}
    if target.get("enabled"):
        if not target.get("name"):
            raise ConfigError(
                "retrieval.target_metric.name is required when enabled",
                code="RETRIEVAL_TARGET_INVALID")
        if target.get("value") is None:
            raise ConfigError(
                "retrieval.target_metric.value is required when enabled",
                code="RETRIEVAL_TARGET_INVALID")
    network = block.get("network")
    if network is not None:
        if not isinstance(network, Mapping):
            raise ConfigError("retrieval.network must be an object",
                              code="RETRIEVAL_NETWORK_INVALID")
        if not isinstance(network.get("enabled", False), bool):
            raise ConfigError("retrieval.network.enabled must be a boolean",
                              code="RETRIEVAL_NETWORK_INVALID")
        timeout = network.get("timeout_seconds", 20)
        if not isinstance(timeout, (int, float)) or isinstance(timeout, bool) \
                or timeout <= 0:
            raise ConfigError(
                "retrieval.network.timeout_seconds must be a positive number",
                code="RETRIEVAL_NETWORK_INVALID")
    profile = block.get("profile", "default")
    profiles = block.get("profiles") or {}
    if profiles:
        selected = profiles.get(profile)
        if selected is None:
            raise ConfigError(
                "retrieval.profile %r has no entry in retrieval.profiles"
                % (profile,), code="RETRIEVAL_PROFILE_INVALID")
        weights = selected.get("weights") or {}
        if weights:
            total = sum(float(value) for value in weights.values())
            if abs(total - 1.0) > 1e-6:
                raise ConfigError(
                    "retrieval.profiles.%s.weights sum to %.6f, expected 1.0"
                    % (profile, total), code="RETRIEVAL_PROFILE_INVALID")


def _read_json(path: Path) -> Dict[str, Any]:
    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise PreferencesUnreadable(path, type(exc).__name__) from exc
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise PreferencesUnreadable(path, "invalid-json") from exc
    if not isinstance(data, dict):
        raise PreferencesUnreadable(path, "not-an-object")
    return data


def deep_merge(base: Mapping[str, Any], override: Mapping[str, Any]) -> Dict[str, Any]:
    """Recursive merge used for ``session_config`` (§6.3).

    Nested dicts merge; scalars and lists replace; ``None`` deletes the key.
    Inputs are not mutated.
    """
    out: Dict[str, Any] = copy.deepcopy(dict(base))
    for key, value in override.items():
        if value is None:
            out.pop(key, None)
        elif isinstance(value, Mapping) and isinstance(out.get(key), Mapping):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def validate_config(config: Mapping[str, Any], *,
                    allowed_keys: Optional[Iterable[str]] = None) -> None:
    """Reject unknown top-level keys (``UNKNOWN_EXTENSION_KEY``)."""
    allowed = set(allowed_keys) if allowed_keys is not None else ROOT_KEYS
    unknown = sorted(set(config) - allowed)
    if unknown:
        raise ConfigError(
            "unknown top-level config key(s): %s" % ", ".join(unknown),
            code="UNKNOWN_EXTENSION_KEY")


def agent_index(config: Mapping[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Map agent id -> agent record; duplicate ids are a config error."""
    index: Dict[str, Dict[str, Any]] = {}
    for agent in config.get("agents", []):
        ident = agent.get("id")
        if not ident:
            raise ConfigError("agent entry without id", code="AGENT_INVALID")
        if ident in index:
            raise ConfigError("duplicate agent id: %s" % ident,
                              code="AGENT_INVALID")
        index[ident] = agent
    return index


def resolve_mode(config: Mapping[str, Any],
                 session_config: Optional[Mapping[str, Any]] = None) -> str:
    """Mode precedence: session_config, then config, then swarm_convergence (CMPX-4)."""
    session_config = session_config or {}
    mode = (session_config.get("mode") or config.get("mode")
            or "swarm_convergence")
    return normalize_mode(mode)