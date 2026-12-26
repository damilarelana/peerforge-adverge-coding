"""Action router with authorization (Parts 206, 262).

The router is the only place an external action is dispatched. Unknown actions
are not delegated to a fallback; missing scopes are not "probably fine".
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, Optional

from adverge.security.authorization import AuthzDecision, PolicyEngine


class RoutingError(PermissionError):
    """Unknown action or unauthorized dispatch."""


@dataclass(frozen=True)
class Handler:
    action: str
    function: Callable[..., Any]
    required_scope: str = ""
    destructive: bool = False


class ActionRouter:
    def __init__(self, policy: Optional[PolicyEngine] = None):
        self.policy = policy or PolicyEngine()
        self._handlers: Dict[str, Handler] = {}

    def register(self, action: str, function: Callable[..., Any], *,
                 required_scope: str = "", destructive: bool = False) -> None:
        if action in self._handlers:
            raise RoutingError("action already registered: %s" % action)
        self._handlers[action] = Handler(action, function, required_scope,
                                         destructive)

    def dispatch(self, action: str, *, scopes: Iterable[str] = (),
                 resource: str = "*", **payload: Any) -> Any:
        handler = self._handlers.get(action)
        if handler is None:
            raise RoutingError("unknown action: %s" % action)
        decision: AuthzDecision = self.policy.evaluate(
            action=action, resource=resource, scopes=scopes)
        if not decision.allowed:
            raise RoutingError("denied %s: %s" % (action, decision.reason))
        if handler.required_scope and handler.required_scope not in set(scopes) \
                and "*" not in set(scopes):
            raise RoutingError("handler requires scope %s" % handler.required_scope)
        return handler.function(**payload)

    def actions(self) -> list[str]:
        return sorted(self._handlers)