"""Exploration preservation (Part 165).

A proposal is safe when it keeps a stated rationale and stays inside the
workspace. The check returns a reason on refusal; it never returns a bare False.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Tuple


def is_safe_proposal(proposal: Dict[str, Any], config: Dict[str, Any]) -> Tuple[bool, str]:
    if not isinstance(proposal, dict) or not proposal:
        return False, "proposal is empty"
    rationale = str(proposal.get("rationale") or proposal.get("reason") or "").strip()
    if not rationale:
        return False, "proposal has no rationale"
    path = str(proposal.get("path") or "").strip()
    root = str((config or {}).get("workspace") or "").strip()
    if path and root:
        try:
            resolved = (Path(root) / path).resolve()
            if Path(root).resolve() not in resolved.parents and resolved != Path(root).resolve():
                return False, "path escapes the workspace"
        except OSError:
            return False, "path cannot be resolved"
    return True, rationale
