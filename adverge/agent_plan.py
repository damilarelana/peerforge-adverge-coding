"""One deterministic agent plan per AC mode (AG1, contract §21.1).

The plan is the single answer to "which exact agents will run, in what order,
with what fallback". It is pure: it reads the in-memory config and session
override, calls no model and reads no credential. The same resolver feeds the
read API, the preview and the engine dispatcher, so a preview cannot drift
from the run it describes.

Contract:

    {"mode": "swarm_convergence",
     "pool": ["opencode", "pi", "omp", "hermes"],
     "selected": ["opencode", "pi"],
     "min_agents": 2, "max_agents": 4,
     "preferred": "opencode",
     "fallback": ["pi", "omp", "hermes"],
     "roles": {"generator": "opencode"},
     "sequence": null,
     "source": "mode-default",
     "warnings": []}

Roster order is preserved. ``selected`` is exact and is never expanded to the
whole pool. ``mode-default`` means ``modes.<mode>`` declared a plan key;
``session-override`` means this run carried an override. A saved plan lives
under the same mode block (pool, min_agents, max_agents, preferred_agent,
fallback, roles, sequence) and is written atomically by :func:`save_plan`.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

from adverge.modes.aliases import normalize_mode

TASK_TREE_MODE = "swarm_tasktree"
_TASK_TREE_ROLE = re.compile(r"^(?:lead|helper-[1-9][0-9]*)$")


def tasktree_role_names(selected: Sequence[str]) -> List[str]:
    """Role slots for a task-tree team: one lead plus helper-1..helper-N-1."""
    chosen = [str(name) for name in selected if str(name)]
    if not chosen:
        return []
    return ["lead"] + ["helper-%d" % index
                       for index in range(1, len(chosen))]


#: Role slots exposed by the modes whose work is defined by a fixed slot.
ROLE_SLOTS: Dict[str, tuple] = {
    "swarm_relay": ("generator", "tester", "fixer"),
    "swarm_sidekick": ("main_agent", "sidekick_agent"),
    "swarm_reviewer": ("reviewer", "author"),
}

#: Floor/ceiling used when a mode does not declare one. These mirror the
#: values the engine used before this module existed; an unconfigured install
#: therefore resolves the same selection it always did.
DEFAULT_MIN = 2
DEFAULT_MAX = 4

#: Mode-specific caller bounds. The verifier is the one AC mode whose engine
#: call already used a different ceiling (2/10); mirroring it here keeps the
#: preview equal to dispatch instead of silently showing four candidates.
#: The AMS phased structure composes three phases (explore, prove, judge), so
#: its floor is the smallest structure that still has all three.
DEFAULT_BOUNDS = {"swarm_solo": (1, 1), "swarm_verifier": (2, 10),
                  "swarm_phased": (3, 4), "swarm_tasktree": (2, 8)}

PLAN_KEYS = ("pool", "min_agents", "max_agents", "preferred_agent",
             "fallback", "roles", "sequence")


class PlanError(ValueError):
    """A plan the engine must refuse before dispatch."""

    def __init__(self, code: str, message: str, **detail: Any):
        super().__init__(message)
        self.code = code
        self.detail = detail


def _as_int(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PlanError("E_PLAN_INVALID", "%s must be a number" % field)
    number = int(value)
    if number != value:
        raise PlanError("E_PLAN_INVALID", "%s must be a whole number" % field)
    return number


def _rows(config: Mapping[str, Any]) -> List[Dict[str, Any]]:
    return [dict(row) for row in (config.get("agents") or [])
            if isinstance(row, Mapping) and row.get("id")]


def _disabled(row: Mapping[str, Any]) -> bool:
    return (row.get("enabled") is False or row.get("disabled") is True
            or str(row.get("status") or "").lower() in ("disabled", "retired"))


def _roster(config: Mapping[str, Any]) -> List[Dict[str, Any]]:
    return _rows(config)


def _ids(value: Any, field: str) -> List[str]:
    if value is None:
        return []
    if not isinstance(value, (list, tuple)):
        raise PlanError("E_PLAN_INVALID", "%s must be an ordered list" % field)
    out: List[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise PlanError("E_PLAN_INVALID",
                            "%s has an empty or non-string entry" % field)
        out.append(item.strip())
    return out


def _known(value: Any, roster: Mapping[str, Mapping[str, Any]], *,
           field: str, strict: bool, warnings: List[str],
           in_pool: Optional[Iterable[str]] = None) -> List[str]:
    entries = _ids(value, field)
    pool = set(in_pool) if in_pool is not None else None
    out: List[str] = []
    seen: set = set()
    for name in entries:
        if name in seen:
            if strict:
                raise PlanError("E_DUPLICATE_AGENT",
                                "%s lists %s twice" % (field, name))
            warnings.append("E_DUPLICATE_AGENT: %s lists %s twice" % (field, name))
            continue
        seen.add(name)
        row = roster.get(name)
        if row is None:
            if strict:
                raise PlanError("E_UNKNOWN_AGENT",
                                "unknown agent: %s" % name)
            warnings.append("E_UNKNOWN_AGENT: %s is not in the roster" % name)
            continue
        if _disabled(row):
            if strict:
                raise PlanError("E_AGENT_DISABLED",
                                "agent %s is disabled" % name)
            warnings.append("E_AGENT_DISABLED: %s is disabled" % name)
            continue
        if pool is not None and name not in pool:
            if strict:
                raise PlanError("E_AGENT_OUTSIDE_POOL",
                                "%s is outside the mode pool" % name)
            warnings.append("E_AGENT_OUTSIDE_POOL: %s is outside the mode pool" % name)
            continue
        out.append(name)
    return out


def _mode_spec(config: Mapping[str, Any], mode: str) -> Dict[str, Any]:
    modes = config.get("modes") if isinstance(config, Mapping) else {}
    if not isinstance(modes, Mapping):
        return {}
    canonical = normalize_mode(mode)
    for key, value in modes.items():
        if normalize_mode(key) == canonical and isinstance(value, Mapping):
            return dict(value)
    return {}


def _roles(config: Mapping[str, Any], session: Mapping[str, Any],
           mode: str, warnings: List[str]) -> Dict[str, str]:
    spec = _mode_spec(config, mode)
    roles: Dict[str, str] = {}
    stored = spec.get("roles")
    if isinstance(stored, Mapping):
        roles.update({str(k): str(v) for k, v in stored.items() if v})
    for key in ROLE_SLOTS.get(mode, ()):
        if spec.get(key):
            roles.setdefault(key, str(spec[key]))
    session_roles = session.get("roles")
    if isinstance(session_roles, Mapping):
        for key, value in session_roles.items():
            if value:
                roles[str(key)] = str(value)
    for key in ROLE_SLOTS.get(mode, ()):
        if session.get(key):
            roles.setdefault(key, str(session[key]))
    return roles


def _preferred(config: Mapping[str, Any], session: Mapping[str, Any],
               spec: Mapping[str, Any], pool: Sequence[str],
               strict: bool, warnings: List[str]) -> Optional[str]:
    raw = session.get("preferred_agent") if "preferred_agent" in session \
        else spec.get("preferred_agent")
    if raw in (None, ""):
        return None
    name = str(raw).strip()
    if name not in pool:
        if strict:
            raise PlanError("E_PREFERRED_OUTSIDE_POOL",
                            "%s is not in the mode pool" % name)
        warnings.append("E_PREFERRED_OUTSIDE_POOL: %s is not in the mode pool" % name)
        return None
    return name


def _fallback(session: Mapping[str, Any], spec: Mapping[str, Any],
              pool: Sequence[str],
              roster: Mapping[str, Mapping[str, Any]], selected: Sequence[str],
              strict: bool, warnings: List[str]) -> List[str]:
    declared = session.get("fallback_agents") if "fallback_agents" in session \
        else spec.get("fallback")
    if declared is not None:
        names = _known(declared, roster, field="fallback", strict=strict,
                       warnings=warnings, in_pool=pool)
        return names
    # A default fallback is the rest of the pool, in roster order, after the
    # first selected agent. It is not an expansion of the selection.
    leader = selected[0] if selected else None
    names = [name for name in pool if name != leader]
    return names


def _tasktree_role_slots(selected: Sequence[str], explicit: Mapping[str, Any],
                         warnings: List[str], *, strict: bool) -> Dict[str, str]:
    """Resolve lead + helper-N as a bijection over the selected harnesses.

    Explicit roles are honoured first (one harness per role, each once); any
    unfilled slot takes the next unassigned harness in selected order. Invalid
    role names, out-of-range slots, duplicate harnesses and roles naming a
    harness outside the selection are refused in strict mode (save/dispatch)
    and reported as warnings on the read/preview path.
    """
    names = tasktree_role_names(selected)
    if not names:
        return {}
    roles: Dict[str, str] = {}
    allowed = set(names)
    allowed_values = set(selected)
    for role, agent in (explicit or {}).items():
        role_name = str(role)
        if not _TASK_TREE_ROLE.match(role_name):
            message = ("unknown role %r; use lead and helper-1..helper-%d"
                       % (role_name, max(0, len(names) - 1)))
            if strict:
                raise PlanError("E_TASK_TREE_ROLE", message, roles=message)
            warnings.append(message)
            continue
        if role_name not in allowed:
            message = ("role %s has no slot for %d selected harness(es); use %s"
                       % (role_name, len(selected), ", ".join(names)))
            if strict:
                raise PlanError("E_ROLE_OUTSIDE_SELECTION", message, roles=message)
            warnings.append(message)
            continue
        if not isinstance(agent, str) or not agent.strip():
            message = "role %s must name one harness" % role_name
            if strict:
                raise PlanError("E_PLAN_INVALID", message, roles=message)
            warnings.append(message)
            continue
        agent_name = agent.strip()
        if agent_name not in allowed_values:
            message = ("role %s names %s, which is not selected"
                       % (role_name, agent_name))
            if strict:
                raise PlanError("E_ROLE_OUTSIDE_SELECTION", message, roles=message)
            warnings.append("E_ROLE_OUTSIDE_SELECTION: " + message)
            continue
        if agent_name in roles.values():
            message = "harness %s is assigned to more than one role" % agent_name
            if strict:
                raise PlanError("E_ROLE_DUPLICATE", message, roles=message)
            warnings.append(message)
            continue
        roles[role_name] = agent_name
    for role in names:
        if role in roles:
            continue
        remaining = [name for name in selected if name not in roles.values()]
        if remaining:
            roles[role] = remaining[0]
    return roles


def resolve_plan(config: Mapping[str, Any], mode: str,
                 session_config: Optional[Mapping[str, Any]] = None, *,
                 minimum: Optional[int] = None,
                 maximum: Optional[int] = None,
                 strict: bool = False) -> Dict[str, Any]:
    """Resolve one mode's exact plan.

    ``strict`` turns a warning into :class:`PlanError`; the write path uses it,
    the read/preview path does not. ``minimum``/``maximum`` are the caller's
    mode-specific bounds (solo passes 1/1, verifier 2/10), matching the old
    ``select_agents`` arguments.
    """
    session = dict(session_config or {})
    mode = normalize_mode(mode)
    warnings: List[str] = []
    roster_rows = _roster(config)
    roster = {str(row["id"]): row for row in roster_rows}
    spec = _mode_spec(config, mode)

    declared_pool = spec.get("pool")
    if declared_pool is not None:
        wanted = _known(declared_pool, roster, field="pool", strict=strict,
                        warnings=warnings)
        wanted_set = set(wanted)
        pool = [str(row["id"]) for row in roster_rows
                if str(row["id"]) in wanted_set and not _disabled(row)]
    else:
        pool = [str(row["id"]) for row in roster_rows if not _disabled(row)]
    if not pool:
        if strict:
            raise PlanError("E_NO_ELIGIBLE_AGENT", "the roster has no eligible agent")
        warnings.append("E_NO_ELIGIBLE_AGENT: the roster has no eligible agent")

    explicit_ceiling = maximum is not None or spec.get("max_agents") is not None
    if minimum is not None:
        floor = _as_int(minimum, "minimum")
    elif spec.get("min_agents") is not None:
        floor = _as_int(spec.get("min_agents"), "min_agents")
    else:
        floor = DEFAULT_BOUNDS.get(mode, (DEFAULT_MIN, DEFAULT_MAX))[0]
    if maximum is not None:
        ceiling = _as_int(maximum, "maximum")
    elif spec.get("max_agents") is not None:
        ceiling = _as_int(spec.get("max_agents"), "max_agents")
    else:
        ceiling = DEFAULT_BOUNDS.get(mode, (DEFAULT_MIN, DEFAULT_MAX))[1]
    if mode == "swarm_sequential" and maximum is None and spec.get("max_agents") is None:
        ceiling = max(2, len(pool))
    if floor < 1 or ceiling < floor:
        raise PlanError("E_MIN_MAX", "minimum must be >= 1 and <= maximum")
    if pool and floor > len(pool):
        if strict:
            raise PlanError("E_MIN_ABOVE_POOL",
                            "min_agents %d exceeds the %d eligible agents"
                            % (floor, len(pool)))
        warnings.append("E_MIN_ABOVE_POOL: min_agents %d exceeds %d eligible agents"
                        % (floor, len(pool)))
        floor = len(pool)
    if pool and ceiling > len(pool):
        if explicit_ceiling:
            warnings.append("E_MAX_ABOVE_POOL: max_agents %d exceeds %d eligible agents"
                            % (ceiling, len(pool)))
        ceiling = len(pool)

    preferred = _preferred(config, session, spec, pool, strict, warnings)
    roles = _roles(config, session, mode, warnings)
    for key, value in list(roles.items()):
        if value not in pool:
            if strict:
                raise PlanError("E_ROLE_OUTSIDE_POOL",
                                "role %s names %s, which is outside the pool"
                                % (key, value))
            warnings.append("E_ROLE_OUTSIDE_POOL: role %s names %s, outside the pool"
                            % (key, value))
            roles.pop(key, None)
        elif _disabled(roster.get(value, {})):
            if strict:
                raise PlanError("E_AGENT_DISABLED",
                                "role %s names disabled agent %s" % (key, value))
            warnings.append("E_AGENT_DISABLED: role %s names %s" % (key, value))
            roles.pop(key, None)

    source = "mode-default" if any(key in spec for key in PLAN_KEYS) else "roster-default"
    if any(key in session for key in ("agents", "sequence", "preferred_agent",
                                      "fallback_agents", "roles")):
        source = "session-override"

    sequence: Optional[List[str]] = None
    raw_sequence = session.get("sequence") if "sequence" in session else spec.get("sequence")
    if raw_sequence is not None:
        names = _known(raw_sequence, roster, field="sequence", strict=strict,
                       warnings=warnings, in_pool=pool)
        if len(names) != len(set(names)):
            # _known already refused strict duplicates; this is defensive for
            # a caller that bypassed it.
            names = list(dict.fromkeys(names))
        sequence = names
    if mode == "swarm_sequential":
        if not sequence:
            if strict:
                raise PlanError("E_SEQ_EMPTY",
                                "an ordered sequence of at least two in-pool "
                                "harnesses is required")
            warnings.append("E_SEQ_EMPTY: no saved sequence for swarm_sequential")
        elif len(sequence) < 2:
            if strict:
                raise PlanError("E_SEQ_TOO_SHORT",
                                "a chain needs at least two agents")
            warnings.append("E_SEQ_TOO_SHORT: the chain has one agent")

    requested_raw = session.get("agents")
    if requested_raw is not None:
        requested = _known(requested_raw, roster, field="agents", strict=strict,
                           warnings=warnings, in_pool=pool)
        if len(requested) < floor:
            # Preserve the pre-plan behaviour: a request below the floor is
            # widened to the mode's quorum, never to an arbitrary agent.
            selected = list(pool[:ceiling])
            if requested:
                warnings.append("E_BELOW_MIN: %d requested agents is below the "
                                "floor of %d; the mode quorum is used"
                                % (len(requested), floor))
        else:
            selected = requested[:ceiling]
    elif mode == "swarm_solo":
        if preferred in pool:
            selected = [preferred]
        elif pool:
            selected = [pool[0]]
        else:
            selected = []
    elif mode == "swarm_sequential":
        selected = list(sequence or [])
    elif mode == TASK_TREE_MODE:
        if spec:
            selected = list(pool[:max(1, min(floor, ceiling))])
        else:
            selected = list(pool[:ceiling])
    elif roles:
        selected = list(dict.fromkeys(roles[key] for key in ROLE_SLOTS.get(mode, ())
                                      if roles.get(key) in pool))
        if not selected:
            selected = list(pool[:ceiling])
    else:
        selected = list(pool[:ceiling])

    if mode == "swarm_sequential" and sequence and selected != sequence:
        selected = list(sequence)
    if not selected and strict and mode != "swarm_sequential":
        raise PlanError("E_NO_SELECTION", "the plan selects no agent")

    fallback = _fallback(session, spec, pool, roster, selected, strict, warnings)
    if mode == "swarm_solo" and selected:
        fallback = [name for name in fallback if name != selected[0]]
    if mode == TASK_TREE_MODE:
        if len(selected) < 2:
            message = ("swarm_tasktree needs a lead and at least one helper; "
                       "select at least 2 harnesses (raise min_agents)")
            if strict:
                raise PlanError("E_TASK_TREE_TEAM", message, min_agents=message)
            warnings.append("E_TASK_TREE_TEAM: " + message)
        roles = _tasktree_role_slots(selected, roles, warnings, strict=strict)
    else:
        for key, value in roles.items():
            if selected and value not in selected:
                if strict:
                    raise PlanError("E_ROLE_OUTSIDE_SELECTION",
                                    "role %s names %s, which is not selected"
                                    % (key, value))
                warnings.append("E_ROLE_OUTSIDE_SELECTION: role %s names %s, not selected"
                                % (key, value))

    return {
        "mode": mode,
        "pool": list(pool),
        "selected": list(selected),
        "min_agents": floor,
        "max_agents": ceiling,
        "preferred": preferred,
        "fallback": list(fallback),
        "roles": dict(roles),
        "sequence": list(sequence) if sequence is not None else None,
        "source": source,
        "warnings": warnings,
    }


def plans_for(config: Mapping[str, Any], modes: Sequence[str]) -> List[Dict[str, Any]]:
    """Resolve every requested mode without letting one bad block fail the read."""
    out: List[Dict[str, Any]] = []
    for mode in modes:
        try:
            out.append(resolve_plan(config, mode))
        except PlanError as exc:
            out.append({
                "mode": normalize_mode(mode), "pool": [], "selected": [],
                "min_agents": None, "max_agents": None, "preferred": None,
                "fallback": [], "roles": {}, "sequence": None,
                "source": "invalid", "warnings": ["%s: %s" % (exc.code, exc)],
            })
    return out


def _validate_spec_list(value: Any, roster: Mapping[str, Mapping[str, Any]],
                        field: str, *, in_pool: Optional[Iterable[str]] = None,
                        minimum: int = 0) -> List[str]:
    names = _known(value, roster, field=field, strict=True, warnings=[],
                   in_pool=in_pool)
    if len(names) < minimum:
        raise PlanError("E_PLAN_INVALID",
                        "%s needs at least %d agent(s)" % (field, minimum))
    return names


def _atomic_write(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    text = json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    with open(tmp, "w", encoding="utf-8") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(handle.fileno())
    tmp.replace(path)


def save_plan(engine_path: Path | str, mode: str,
              payload: Mapping[str, Any]) -> Dict[str, Any]:
    """Validate and atomically persist one mode's plan.

    Only the plan keys are touched; every other mode and top-level block is
    preserved byte-for-byte through a JSON round-trip. A refusal happens before
    the temp file exists, so the config is unchanged.
    """
    path = Path(str(engine_path))
    if not path.exists():
        raise PlanError("E_CONFIG_MISSING", "engine config not found: %s" % path)
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PlanError("E_CONFIG_UNREADABLE", "cannot read engine config: %s" % exc) from exc
    if not isinstance(doc, dict):
        raise PlanError("E_CONFIG_UNREADABLE", "engine config is not an object")
    modes = doc.get("modes") if isinstance(doc.get("modes"), dict) else {}
    mode = normalize_mode(mode)
    if mode not in {normalize_mode(key) for key in modes}:
        raise PlanError("E_UNKNOWN_MODE", "unknown mode: %s" % mode)
    stored_key = next(key for key in modes if normalize_mode(key) == mode)
    spec = dict(modes.get(stored_key) or {})
    roster = {str(row["id"]): row for row in _rows(doc)}

    if "pool" in payload:
        raw = payload.get("pool")
        if raw in (None, []):
            spec.pop("pool", None)
        else:
            spec["pool"] = _validate_spec_list(raw, roster, "pool", minimum=1)
    if spec.get("pool"):
        declared = {str(name) for name in spec["pool"]}
        effective_pool = [str(row["id"]) for row in _rows(doc)
                          if str(row["id"]) in declared and not _disabled(row)]
    else:
        effective_pool = [str(row["id"]) for row in _rows(doc)
                          if not _disabled(row)]

    if "min_agents" in payload:
        if payload.get("min_agents") in (None, ""):
            spec.pop("min_agents", None)
        else:
            spec["min_agents"] = _as_int(payload.get("min_agents"), "min_agents")
    if mode == TASK_TREE_MODE:
        floor_value = spec.get("min_agents", DEFAULT_BOUNDS[TASK_TREE_MODE][0])
        if _as_int(floor_value, "min_agents") < 2:
            message = ("swarm_tasktree needs a lead and at least one helper; "
                       "min_agents must be at least 2")
            raise PlanError("E_TASK_TREE_TEAM", message, min_agents=message)
    if "max_agents" in payload:
        if payload.get("max_agents") in (None, ""):
            spec.pop("max_agents", None)
        else:
            spec["max_agents"] = _as_int(payload.get("max_agents"), "max_agents")
    bounds = DEFAULT_BOUNDS.get(mode, (DEFAULT_MIN, DEFAULT_MAX))
    floor = spec.get("min_agents", bounds[0])
    ceiling = spec.get("max_agents", bounds[1])
    floor = _as_int(floor, "min_agents")
    ceiling = _as_int(ceiling, "max_agents")
    if floor < 1 or ceiling < floor:
        raise PlanError("E_MIN_MAX", "minimum must be >= 1 and <= maximum")
    if "max_agents" in payload and effective_pool and ceiling > len(effective_pool):
        raise PlanError("E_MAX_ABOVE_POOL",
                        "max_agents %d exceeds the %d agents in the pool"
                        % (ceiling, len(effective_pool)))
    if effective_pool and floor > len(effective_pool):
        raise PlanError("E_MIN_ABOVE_POOL",
                        "min_agents %d exceeds the %d agents in the pool"
                        % (floor, len(effective_pool)))
    if not effective_pool:
        raise PlanError("E_NO_ELIGIBLE_AGENT", "the mode pool has no eligible agent")

    if "preferred_agent" in payload:
        raw = payload.get("preferred_agent")
        if raw in (None, ""):
            spec.pop("preferred_agent", None)
        else:
            name = str(raw).strip()
            if name not in effective_pool:
                raise PlanError("E_PREFERRED_OUTSIDE_POOL",
                                "%s is not in the mode pool" % name)
            spec["preferred_agent"] = name
    if "fallback" in payload:
        raw = payload.get("fallback")
        if raw in (None, []):
            spec.pop("fallback", None)
        else:
            spec["fallback"] = _validate_spec_list(
                raw, roster, "fallback", in_pool=effective_pool)
    if "sequence" in payload:
        raw = payload.get("sequence")
        if raw in (None, []):
            if mode == "swarm_sequential":
                raise PlanError("E_SEQ_EMPTY",
                                "an ordered sequence of at least two in-pool "
                                "harnesses is required")
            spec.pop("sequence", None)
        else:
            spec["sequence"] = _validate_spec_list(
                raw, roster, "sequence", in_pool=effective_pool,
                minimum=2 if mode == "swarm_sequential" else 0)
    if "roles" in payload:
        raw = payload.get("roles")
        if raw in (None, {}):
            spec.pop("roles", None)
        elif not isinstance(raw, Mapping):
            raise PlanError("E_PLAN_INVALID", "roles must be an object")
        else:
            roles = {}
            for key, value in raw.items():
                key_name = str(key)
                name = str(value).strip() if value not in (None, "") else ""
                if not name:
                    continue
                if mode == TASK_TREE_MODE and not _TASK_TREE_ROLE.match(key_name):
                    message = ("unknown role %r; use lead and helper-1..helper-N"
                               % key_name)
                    raise PlanError("E_TASK_TREE_ROLE", message, roles=message)
                if name not in roster:
                    raise PlanError("E_UNKNOWN_AGENT",
                                    "role %s names unknown agent %s" % (key_name, name))
                if _disabled(roster[name]):
                    raise PlanError("E_AGENT_DISABLED",
                                    "role %s names disabled agent %s" % (key_name, name))
                if name not in effective_pool:
                    raise PlanError("E_ROLE_OUTSIDE_POOL",
                                    "role %s names %s, which is outside the pool"
                                    % (key_name, name))
                if mode == TASK_TREE_MODE and name in roles.values():
                    message = "harness %s is assigned to more than one role" % name
                    raise PlanError("E_ROLE_DUPLICATE", message, roles=message)
                roles[key_name] = name
            spec["roles"] = roles
    if mode == "swarm_sequential":
        seq = spec.get("sequence")
        if not isinstance(seq, list) or len(seq) < 2:
            raise PlanError("E_SEQ_EMPTY",
                            "an ordered sequence of at least two in-pool "
                            "harnesses is required")

    if stored_key != mode:
        modes.pop(stored_key, None)
    modes[mode] = spec
    doc["modes"] = modes
    # The write path is strict: a saved plan must resolve without warnings it
    # can act on. Max-above-pool and warnings are still allowed when the file
    # already carried them; only refusals stop the save.
    resolved = resolve_plan(doc, mode, strict=True)
    _atomic_write(path, doc)
    return resolved
