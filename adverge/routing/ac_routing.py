"""Binding-neutral model routing for coding runs.

The operator's harness mapping is the dispatch instruction. A declared agent
route is the offline/config fallback. No provider or model literal is enforced.
"""
from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional

from adverge.routing import provider_store

UTILITY_CALLS: Mapping[str, str] = {
    "query_understanding": "Prompt-subject classifier and decision-model chain",
    "decision_model": "Local decision-model chain for task understanding",
    "audit": "Phased-mode judge and review helper model call",
    "autosim": "AutoSim program-discovery agent",
}

UTILITY_STAGES = tuple(UTILITY_CALLS)


def _agent_row(config: Optional[Mapping[str, Any]], harness: str) -> Dict[str, Any]:
    for row in (config or {}).get("agents", []) or []:
        if str(row.get("id") or "") == harness:
            return dict(row)
    return {}


def _target_record(provider_id: str) -> Optional[Dict[str, Any]]:
    if not provider_id:
        return None
    try:
        return (provider_store.effective_record(provider_id)
                or provider_store.record(provider_id))
    except Exception:  # noqa: BLE001 - unreadable store is a route failure
        return None


def route_for_agent(agent: Mapping[str, Any],
                    config: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """Resolve one agent row through mappings, else its declared route."""
    harness = str(agent.get("id") or agent.get("harness") or "").strip()
    route: Dict[str, Any] = {
        "ok": False, "harness": harness, "provider_id": "", "model": "",
        "base_url": "", "reason": "harness_unmapped",
    }
    try:
        mappings = provider_store.load_mappings(config=config)
    except Exception as exc:  # noqa: BLE001
        route["reason"] = "route_unavailable: %s" % exc
        return route
    mapped = mappings.get(harness)
    if mapped is not None:
        problems = provider_store.mapping_problems(harness)
        provider_id = str(mapped.get("provider_id") or "")
        target = _target_record(provider_id)
        if problems:
            route["reason"] = "route_unavailable: " + "; ".join(problems)
            route["provider_id"] = provider_id
            return route
        model = str(mapped.get("model_id") or (target or {}).get("model") or "")
        route.update({
            "ok": True, "reason": "bound", "provider_id": provider_id,
            "model": model, "record": target,
            "base_url": str((target or {}).get("base_url")
                            or agent.get("api_base") or ""),
            "api_protocol": str((target or {}).get("api_protocol")
                                or "openai-chat"),
            "key_required": bool((target or {}).get("key_required", True)),
        })
        return route

    declared_model = str(agent.get("api_backend") or agent.get("model") or "").strip()
    declared_base = str(agent.get("api_base") or "").strip()
    if declared_model and declared_base:
        provider_id = str(agent.get("provider_id") or agent.get("harness")
                          or harness)
        protocol = str(agent.get("api_protocol") or "openai-chat")
        key_required = bool(agent.get("key_required", True))
        record = {
            "id": provider_id, "provider": str(agent.get("provider") or provider_id),
            "base_url": declared_base, "model": declared_model,
            "models": [{"id": declared_model}], "api_protocol": protocol,
            "api_key_env": str(agent.get("api_key_env") or ""),
            "key_required": key_required,
        }
        route.update({
            "ok": True, "reason": "declared_config",
            "provider_id": provider_id, "model": declared_model,
            "base_url": declared_base, "api_protocol": protocol,
            "key_required": key_required, "record": record,
        })
        return route
    if not declared_model:
        route["reason"] = "no_model"
    elif not declared_base:
        route["reason"] = "no_endpoint"
    return route


def validate_agent_route(agent: Mapping[str, Any],
                         config: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    route = route_for_agent(agent, config=config)
    if not route.get("ok"):
        route["detail"] = (
            "agent %r has no complete model route (%s); bind its harness in "
            "harness_mappings or declare api_backend + api_base"
            % (agent.get("id"), route.get("reason")))
    return route


def _agent_for_harness(config: Mapping[str, Any], harness: str) -> Dict[str, Any]:
    row = _agent_row(config, harness)
    return row or {"id": harness, "harness": harness}


def resolve_mode_routes(mode: str, config: Mapping[str, Any],
                        session_config: Optional[Mapping[str, Any]] = None,
                        *, limit: Optional[int] = None) -> List[Dict[str, Any]]:
    """Routes for a mode plan's selected harnesses, in plan order."""
    from adverge import agent_plan

    plan = agent_plan.resolve_plan(config, mode, session_config)
    selected = list(plan.get("selected") or [])
    routes: List[Dict[str, Any]] = []
    for harness in selected:
        route = route_for_agent(_agent_for_harness(config, harness), config=config)
        route.update({"mode": mode, "role": "selected"})
        routes.append(route)
        if limit is not None and len(routes) >= limit:
            break
    return routes


def resolve_stage_route(stage: str, config: Mapping[str, Any],
                        session_config: Optional[Mapping[str, Any]] = None,
                        *, role: str = "") -> Dict[str, Any]:
    """Resolve a utility or main-stage route through the mode plan."""
    from adverge import agent_plan, stage_modes

    session = dict(session_config or {})
    if stage in stage_modes.UTILITY_STAGES:
        mode = stage_modes.effective_utility_mode(session, stage)
    else:
        mode = stage_modes.effective_stage_mode(session, stage)
    try:
        plan = agent_plan.resolve_plan(config, mode, session)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "mode": mode, "reason": "plan_unavailable: %s" % exc,
                "harness": "", "provider_id": "", "model": ""}
    selected = plan.get("selected") or []
    roles = plan.get("roles") or {}
    harness = ""
    if role:
        harness = str(roles.get(role) or "")
    if not harness:
        harness = str(plan.get("preferred") or "")
    if not harness and selected:
        harness = str(selected[0])
    if not harness:
        return {"ok": False, "mode": mode, "reason": "no_bound_harness",
                "harness": "", "provider_id": "", "model": ""}
    route = route_for_agent(_agent_for_harness(config, harness), config=config)
    route.update({"mode": mode, "role": role or "preferred"})
    return route
