"""Schema-driven tool input repair (Part 261).

A malformed tool call is repaired only where the schema makes the repair
unambiguous: a missing optional key takes its default, a numeric string becomes
a number, a single value becomes a one-element list. A missing required key is
an error, not a guess.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping, Optional

TYPES = {
    "string": lambda value: str(value),
    "integer": lambda value: int(str(value).strip()),
    "number": lambda value: float(str(value).strip()),
    "boolean": lambda value: str(value).strip().lower() in ("1", "true", "yes", "on"),
    "array": lambda value: value if isinstance(value, list) else [value],
    "object": lambda value: value if isinstance(value, dict) else None,
}


class RepairError(ValueError):
    """The input cannot be repaired without guessing."""


def repair(arguments: Mapping[str, Any], schema: Mapping[str, Any]) -> Dict[str, Any]:
    properties = schema.get("properties", {}) or {}
    required = list(schema.get("required", []) or [])
    repaired = dict(arguments)
    changes = []
    errors = []
    for key in required:
        if key not in repaired:
            errors.append("missing required key: %s" % key)
    for key, spec in properties.items():
        if key not in repaired:
            if "default" in spec:
                repaired[key] = spec["default"]
                changes.append({"key": key, "change": "default"})
            continue
        value = repaired[key]
        expected = spec.get("type")
        if not expected:
            continue
        try:
            converted = TYPES[expected](value)
        except (KeyError, TypeError, ValueError) as exc:
            errors.append("cannot convert %s to %s: %s" % (key, expected, exc))
            continue
        if converted is None:
            errors.append("cannot convert %s to %s" % (key, expected))
            continue
        if converted != value:
            repaired[key] = converted
            changes.append({"key": key, "change": "coerced", "from": value,
                            "to": converted})
        if spec.get("minimum") is not None and isinstance(converted, (int, float)):
            if converted < spec["minimum"]:
                repaired[key] = spec["minimum"]
                changes.append({"key": key, "change": "clamped_min"})
        if spec.get("maximum") is not None and isinstance(converted, (int, float)):
            if converted > spec["maximum"]:
                repaired[key] = spec["maximum"]
                changes.append({"key": key, "change": "clamped_max"})
    unknown = sorted(set(arguments) - set(properties))
    return {"ok": not errors, "arguments": repaired, "changes": changes,
            "errors": errors, "unknown_keys": unknown}


def repair_or_raise(arguments: Mapping[str, Any],
                    schema: Mapping[str, Any]) -> Dict[str, Any]:
    report = repair(arguments, schema)
    if not report["ok"]:
        raise RepairError("; ".join(report["errors"]))
    return report