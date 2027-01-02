"""Skill tier 1 — structural validation (Part 64).

Cheap, deterministic checks run before a skill is stored: identity, a real
description, a body, size limits, and no placeholder text. Tier 1 never judges
usefulness; it only rejects records that cannot be evaluated later.
"""
from __future__ import annotations

import re
from typing import Any, Dict

NAME = re.compile(r"^[a-z][a-z0-9_-]{2,63}$")
PLACEHOLDERS = ("TODO", "FIXME", "lorem ipsum", "PLACEHOLDER")
MAX_BODY = 20_000
MIN_DESCRIPTION = 20


def validate(record: Dict[str, Any]) -> Dict[str, Any]:
    errors = []
    name = str(record.get("name", ""))
    if not NAME.match(name):
        errors.append("name must match %s" % NAME.pattern)
    description = str(record.get("description", "")).strip()
    if len(description) < MIN_DESCRIPTION:
        errors.append("description shorter than %d chars" % MIN_DESCRIPTION)
    body = str(record.get("body", "")).strip()
    if not body:
        errors.append("body is empty")
    if len(body) > MAX_BODY:
        errors.append("body exceeds %d chars" % MAX_BODY)
    lowered = body.lower()
    for marker in PLACEHOLDERS:
        if marker.lower() in lowered:
            errors.append("body contains placeholder %r" % marker)
            break
    if record.get("kind") not in ("procedure", "heuristic", "contract", "fact"):
        errors.append("kind must be procedure/heuristic/contract/fact")
    return {"tier": 1, "ok": not errors, "errors": errors,
            "name": name, "description_chars": len(description),
            "body_chars": len(body)}