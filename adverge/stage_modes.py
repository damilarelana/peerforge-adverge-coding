"""Stage modes for the coding pipeline.

The input mode is the default for every model-call-dependent stage. A session
may override a stage without changing the global mode. Deterministic gates are
not stage modes; they always run.
"""
from __future__ import annotations

import json
import os
from typing import Any, Mapping, Optional

MODES = ("swarm_solo", "swarm_relay", "swarm_sequential", "swarm_convergence",
         "swarm_sidekick", "swarm_verifier", "swarm_reviewer", "swarm_batch",
         "swarm_rsi", "swarm_system")
STAGES = ("generate", "critique", "revise", "verify", "batch_decompose",
          "sequential")

#: Internal model-call stages that are not AC workflow layers. They follow the
#: same utility scope convention as the other four products.
UTILITY_STAGES = ("query_understanding", "decision_model", "audit",
                  "autosim")

#: Stages that take a per-stage override. ``generate`` and ``sequential`` are
#: controlled by the run mode (the panel and the chain), not by a stage select:
#: the workbench matrix deliberately offers only the two model layers, and a
#: dropdown that cannot change the run would be a fake control.
STAGE_OVERRIDE_STAGES = ("critique", "revise")

#: Deterministic stages never take a mode. ``batch_decompose`` is here because
#: ``swarm_batch`` splits the task with ``adverge.lib.extract_stages`` (heading
#: parsing), not with a model call.
DETERMINISTIC_STAGES = ("verify", "batch_decompose")

#: Worst-case call counts for the modes whose shape is fixed. The roster and
#: the round ceiling make ``convergence`` (2-4 agents x up to 3 rounds) and the
#: chain modes config-dependent; those modes are named in CALLS_BOUNDARY rather
#: than guessed. ``None`` means "computed from the roster by the caller".
CALLS: Mapping[str, Mapping[str, int]] = {
    "generate": {
        "swarm_solo": 1,
        "swarm_relay": 3,
        "swarm_sidekick": 2,
        "swarm_verifier": 5,
        "swarm_reviewer": 1,
        "swarm_batch": 1,
    },
    "critique": {
        "swarm_solo": 0,
        "swarm_reviewer": 0,
        "swarm_relay": 3,
        "swarm_sidekick": 2,
        "swarm_verifier": 0,
        "swarm_batch": 0,
    },
    "revise": {
        "swarm_solo": 0,
        "swarm_reviewer": 0,
        "swarm_relay": 3,
        "swarm_sidekick": 2,
        "swarm_verifier": 0,
        "swarm_batch": 0,
    },
}

#: Why a stage/mode pair has no literal count.
CALLS_BOUNDARY: Mapping[str, str] = {
    "generate": ("The convergence panel size and the RSI/system/batch pools are "
                 "configuration-owned; the roster decides the count."),
    "sequential": ("The chain runs one harness per pass, bounded by the active "
                   "pool and the chain steps; the chain decides the count."),
}


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in ("1", "true", "on", "yes")


def normalize_ac_scope(value: Any, *, default: bool = True) -> dict:
    """Validate ``ac_scope``: only the utility boolean is accepted."""
    if value is None:
        return {"utility": bool(default)}
    if not isinstance(value, Mapping):
        raise ValueError("ac_scope must be an object")
    unknown = sorted(set(str(key) for key in value) - {"utility"})
    if unknown:
        raise ValueError("unknown ac_scope key(s): " + ", ".join(unknown))
    return {"utility": _truthy(value.get("utility", default))}


def normalize_utility_modes(value: Any) -> dict:
    """Validate per-utility mode overrides (stage -> canonical AC mode)."""
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise ValueError("utility_modes must be an object")
    out = {}
    for raw_key, raw_mode in value.items():
        key = str(raw_key)
        if key not in UTILITY_STAGES:
            raise ValueError("unknown utility stage: %s" % key)
        if raw_mode in ("", None):
            continue
        if not isinstance(raw_mode, str) or raw_mode not in MODES:
            raise ValueError("invalid utility mode for %s: %r" % (key, raw_mode))
        out[key] = raw_mode
    return out


def _utility_enabled(session: Mapping[str, Any]) -> bool:
    if isinstance(session.get("ac_scope"), Mapping):
        return _truthy(session["ac_scope"].get("utility", True))
    raw = os.environ.get("ADVERGE_UTILITY_SCOPE")
    if raw is not None:
        return _truthy(raw)
    return True


def effective_utility_mode(session_config: Optional[Mapping[str, Any]],
                           stage: str, *, default: Optional[str] = None) -> str:
    """Utility stage mode: OFF -> swarm_solo; ON -> override/global."""
    session = dict(session_config or {})
    if not _utility_enabled(session):
        return "swarm_solo"
    raw_modes = session.get("utility_modes")
    if not isinstance(raw_modes, Mapping):
        raw = os.environ.get("ADVERGE_UTILITY_MODES")
        if raw:
            try:
                parsed = json.loads(raw)
                raw_modes = parsed if isinstance(parsed, Mapping) else {}
            except ValueError:
                raw_modes = {}
        else:
            raw_modes = {}
    if stage in raw_modes and raw_modes.get(stage) in MODES:
        return str(raw_modes[stage])
    if isinstance(session.get("stage_modes"), Mapping):
        value = session["stage_modes"].get(stage)
        if isinstance(value, str) and value in MODES:
            return value
    value = session.get("mode") or default or "swarm_convergence"
    return value if isinstance(value, str) and value in MODES else "swarm_convergence"


def effective_stage_mode(session_config: Optional[Mapping[str, Any]],
                         stage: str, *, default: Optional[str] = None) -> str:
    """The mode for one stage: explicit override > global mode > default."""
    if stage in UTILITY_STAGES:
        return effective_utility_mode(session_config, stage, default=default)
    session = session_config or {}
    overrides = session.get("stage_modes")
    if isinstance(overrides, Mapping):
        value = overrides.get(stage)
        if isinstance(value, str) and value in MODES:
            return value
    value = session.get("mode") or default or "swarm_convergence"
    return value if isinstance(value, str) and value in MODES else "swarm_convergence"


def calls_by_mode(stage: str) -> Optional[Mapping[str, int]]:
    """The declared literal table for a stage, or ``None`` when it is dynamic."""
    table = CALLS.get(stage)
    return dict(table) if table else None


def calls_boundary(stage: str) -> str:
    """Why a stage's count is not a literal, or an empty string."""
    return CALLS_BOUNDARY.get(stage, "")
