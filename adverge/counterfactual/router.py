"""Counterfactual routing (Part 333).

Routes a counterfactual question to the component that can answer it. An unknown
kind returns no target, rather than a default guess.
"""
from __future__ import annotations

from typing import Any, Dict


def route(kind: str) -> Dict[str, Any]:
    targets = {"code": "formalization", "behaviour": "simulation",
               "policy": "governance"}
    if kind not in targets:
        return {"target": None, "reason": "unknown counterfactual kind: %s" % kind}
    return {"target": targets[kind], "kind": kind}
