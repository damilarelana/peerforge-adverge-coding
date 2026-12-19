"""Per-mode agent pools, from the command line.

`select_agents(..., mode=...)` in `adverge/modes/_common.py` already narrows a session to
a mode's pool, and the pool lives in the config as

    "modes": {"swarm_convergence": {"pool": ["a", "c"], "min_agents": 2}}

Nothing could edit that from the shell, so a pool was a hand-edit of JSON with no check
on the way in and no view of the result. This module is the editor: list the modes, set a
pool, refuse what the resolver would refuse later.

Three rules, each a way the two sides could disagree:

    roster order   agents are stored in roster order — swarm_convergence assigns locks and critique
                   streams by position, so a click order would be a different run
    empty = unset  an empty selection deletes the key rather than writing the roster
                   back, so a roster that grows later is picked up
    min <= pool    a minimum above the pool is refused here, with both numbers named,
                   instead of being logged and shrunk at dispatch
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

ROSTER_KEY = "agents"
POOL_KEY = "pool"


class PoolError(Exception):
    """A refusal: the edit would make the config disagree with itself."""


def config_file(explicit: Optional[str] = None) -> Path:
    from adverge.config_loader import config_path

    return config_path(explicit)


def _read(path: Path) -> Dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise PoolError("config not found: %s" % path)
    except json.JSONDecodeError as exc:
        raise PoolError("config is not valid JSON (%s): %s" % (path, exc))


def _roster(cfg: Mapping[str, Any]) -> List[str]:
    rows = cfg.get(ROSTER_KEY)
    if not isinstance(rows, list):
        return []
    return [str(row.get("id")) for row in rows if isinstance(row, dict) and row.get("id")]


def state(cfg: Mapping[str, Any]) -> Dict[str, Any]:
    roster = _roster(cfg)
    modes = cfg.get("modes") if isinstance(cfg.get("modes"), dict) else {}
    rows = []
    for mode in sorted(modes):
        spec = modes[mode] if isinstance(modes[mode], dict) else {}
        declared = isinstance(spec.get(POOL_KEY), list) and bool(spec[POOL_KEY])
        wanted = [str(x) for x in spec[POOL_KEY]] if declared else roster
        rows.append({
            "mode": mode,
            "declared": declared,
            "pool": [agent for agent in roster if agent in wanted],
            "min_agents": spec.get("min_agents"),
        })
    return {"roster": roster, "modes": rows}


def set_pool(cfg: Dict[str, Any], mode: str, agents: Sequence[str],
             min_agents: Optional[int]) -> Dict[str, Any]:
    """Return the config with `mode`'s pool replaced. Pure: nothing is written here."""
    roster = _roster(cfg)
    if not mode:
        raise PoolError("mode is required")
    unknown = [a for a in agents if a not in roster]
    if unknown:
        raise PoolError("unknown agent(s): %s (roster: %s)"
                        % (", ".join(unknown), ", ".join(roster) or "none"))
    if min_agents is not None:
        if not isinstance(min_agents, int) or min_agents < 0:
            raise PoolError("min_agents must be a whole number >= 0")
        effective = len(agents) or len(roster)
        if min_agents > effective:
            raise PoolError("min_agents %d exceeds the %d agent(s) in the pool"
                            % (min_agents, effective))
    modes = cfg.setdefault("modes", {})
    if not isinstance(modes, dict):
        raise PoolError("config 'modes' is not an object")
    spec = modes.get(mode) if isinstance(modes.get(mode), dict) else {}
    if agents:
        spec[POOL_KEY] = [a for a in roster if a in set(agents)]
    else:
        spec.pop(POOL_KEY, None)
    if min_agents is None:
        spec.pop("min_agents", None)
    else:
        spec["min_agents"] = min_agents
    modes[mode] = spec
    return cfg


def write(path: Path, cfg: Mapping[str, Any]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def run_modes(*, json_out: bool = False, path: Optional[str] = None) -> int:
    try:
        payload = state(_read(config_file(path)))
    except PoolError as exc:
        print(str(exc))
        return 2
    if json_out:
        print(json.dumps(payload, indent=2))
        return 0
    if not payload["modes"]:
        print("no modes in the config; the roster runs unchanged")
        return 0
    print("%-18s %-8s %s" % ("MODE", "MIN", "POOL"))
    for row in payload["modes"]:
        print("%-18s %-8s %s" % (row["mode"],
                                 "-" if row["min_agents"] is None else row["min_agents"],
                                 ", ".join(row["pool"]) or "(empty)"))
    return 0


def run_mode_pool(mode: str, agents_csv: str, min_agents: Optional[int], *,
                  json_out: bool = False, path: Optional[str] = None) -> int:
    agents = [a.strip() for a in (agents_csv or "").split(",") if a.strip()]
    target = config_file(path)
    try:
        cfg = _read(target)
        cfg = set_pool(cfg, mode, agents, min_agents)
        write(target, cfg)
    except PoolError as exc:
        print(str(exc))
        return 2
    return run_modes(json_out=json_out, path=str(target))
