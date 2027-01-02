"""Per-mode agent pools.

Every mode read `config["agents"]`, so "which agents may run swarm_convergence" was a global
setting. A mode may now declare its own pool:

    "modes": {"swarm_convergence": {"pool": ["agent-a", "agent-b"], "min_agents": 2}}

Absent a `pool` key the roster is used unchanged — an unconfigured install behaves
exactly as it did before this module existed.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

from adverge.modes.aliases import normalize_mode

logger = logging.getLogger(__name__)

ROSTER_KEY = "agents"
POOL_KEY = "pool"


def _mode_key(modes: Mapping[str, Any], mode: str) -> Optional[str]:
    """Find the stored block for *mode*, accepting any legacy spelling."""
    canonical = normalize_mode(mode)
    if canonical in modes:
        return canonical
    for key in modes:
        if normalize_mode(key) == canonical:
            return key
    return None


def mode_config(cfg: Mapping[str, Any], mode: str) -> Dict[str, Any]:
    modes = cfg.get("modes")
    if not isinstance(modes, dict):
        return {}
    key = _mode_key(modes, mode)
    spec = modes.get(key) if key is not None else None
    return spec if isinstance(spec, dict) else {}


def mode_pool(cfg: Mapping[str, Any], mode: str) -> List[Dict[str, Any]]:
    """The agents eligible for *mode*, in roster order.

    Roster order is preserved: swarm_convergence assigns locks and critique streams by
    position, so a pool filters the roster and never re-orders it.
    """
    roster = [row for row in cfg.get(ROSTER_KEY) or [] if isinstance(row, dict)]
    wanted = mode_config(cfg, mode).get(POOL_KEY)
    if not isinstance(wanted, list) or not wanted:
        return roster
    ids = [str(name) for name in wanted]
    chosen = [row for row in roster if str(row.get("id")) in ids]
    minimum = mode_config(cfg, mode).get("min_agents")
    if isinstance(minimum, int) and len(chosen) < minimum:
        logger.warning(
            "mode %s wants at least %d agents but its pool resolves to %d; running "
            "with what is available", mode, minimum, len(chosen))
    missing = [name for name in ids if name not in {str(r.get("id")) for r in chosen}]
    if missing:
        logger.warning("mode %s names agents that are not in the roster: %s",
                       mode, ", ".join(missing))
    return chosen


def pool_ids(cfg: Mapping[str, Any], mode: str) -> List[str]:
    return [str(row.get("id")) for row in mode_pool(cfg, mode)]


def set_mode_pool(mode: str, agents: Sequence[str], min_agents: Optional[int],
                  engine_path: Path | str) -> Dict[str, Any]:
    """Write ``modes.<mode>.pool`` (and ``min_agents``) into the engine config.

    An empty *agents* removes the key, restoring the whole roster. Refusals are
    configuration errors, so they are raised here rather than degraded at run time:
    an unknown agent, a minimum the pool cannot satisfy, and a mode whose slot role
    names an agent outside the pool.
    """
    path = Path(str(engine_path))
    doc = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    modes = doc.get("modes") if isinstance(doc.get("modes"), dict) else {}
    mode = normalize_mode(mode)
    stored = _mode_key(modes, mode)
    if stored is None:
        raise ValueError("unknown mode: %s" % mode)
    spec = modes.get(stored) if isinstance(modes.get(stored), dict) else {}
    if stored != mode:
        modes.pop(stored, None)
    roster = [str(row.get("id")) for row in doc.get("agents") or []
              if isinstance(row, dict) and row.get("id")]
    wanted: List[str] = []
    for name in agents or ():
        text = str(name).strip()
        if not text:
            continue
        if text not in roster:
            raise ValueError("unknown agent: %s (roster: %s)"
                             % (text, ", ".join(sorted(roster))))
        if text not in wanted:
            wanted.append(text)

    minimum = min_agents
    if minimum is not None:
        try:
            minimum = int(minimum)
        except (TypeError, ValueError):
            raise ValueError("min_agents must be a number")
        if minimum < 1:
            raise ValueError("min_agents must be at least 1")
        if wanted and minimum > len(wanted):
            raise ValueError("min_agents %d exceeds the %d agents in the pool"
                             % (minimum, len(wanted)))

    roles = spec.get("roles")
    if wanted and isinstance(roles, dict):
        for role, name in roles.items():
            if str(name) not in wanted:
                raise ValueError("role %s is assigned to %s, which is not in the pool"
                                 % (role, name))

    if wanted:
        spec["pool"] = wanted
    else:
        spec.pop("pool", None)
    if minimum is not None:
        spec["min_agents"] = minimum
    modes[mode] = spec
    doc["modes"] = modes
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)
    return {"mode": mode, "pool": wanted, "min_agents": spec.get("min_agents")}
