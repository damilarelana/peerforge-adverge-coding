"""IAM roles (Part 283).

Maps roles to permitted actions. An unknown role is denied, and a wildcard is
explicit rather than implied.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping


class IAM:
    def __init__(self, roles: Mapping[str, Iterable[str]] | None = None):
        self.roles = {str(role): {str(action) for action in actions}
                      for role, actions in (roles or {}).items()}

    def allows(self, role: str, action: str) -> Dict[str, Any]:
        actions = self.roles.get(role)
        if actions is None:
            return {"allowed": False, "reason": "unknown role: %s" % role}
        if "*" in actions or action in actions:
            return {"allowed": True, "role": role}
        return {"allowed": False, "reason": "action not granted: %s" % action}

    def require(self, role: str, action: str) -> None:
        decision = self.allows(role, action)
        if not decision["allowed"]:
            raise PermissionError(decision["reason"])
