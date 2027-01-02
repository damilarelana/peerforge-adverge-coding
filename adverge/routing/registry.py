"""Model registry construction and validation (Part 59, Part 141).

`routing.models` defines a single model record; this module answers the
operational questions around a *set* of them:

* are the rows well formed and uniquely keyed?
* which providers and models does the set expose?
* what happens when a session override names a model that is not declared?

Overrides may only relabel or disable a declared model. They never invent one:
an unknown key is a finding, not an implicit default, because an undeclared
route is exactly how a cost surprise reaches production.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

from adverge.routing.models import Model, Registry

REQUIRED_ROW_KEYS = ("provider", "model")


class RegistryError(ValueError):
    """A registry row or override is not acceptable."""


@dataclass
class ValidationReport:
    ok: bool
    problems: List[Dict[str, Any]] = field(default_factory=list)

    def as_dict(self) -> Dict[str, Any]:
        return {"ok": self.ok, "problems": self.problems,
                "count": len(self.problems)}


def validate_rows(rows: Iterable[Mapping[str, Any]]) -> ValidationReport:
    """Validate raw registry rows; report every problem, not just the first."""
    problems: List[Dict[str, Any]] = []
    seen: Dict[str, int] = {}
    count = 0
    for index, row in enumerate(rows):
        count += 1
        if not isinstance(row, Mapping):
            problems.append({"row": index, "problem": "not an object"})
            continue
        missing = [key for key in REQUIRED_ROW_KEYS if not str(row.get(key, "")).strip()]
        if missing:
            problems.append({"row": index, "problem": "missing keys",
                             "keys": missing})
            continue
        key = "%s/%s" % (row["provider"], row["model"])
        if key in seen:
            problems.append({"row": index, "problem": "duplicate key",
                             "key": key, "first_row": seen[key]})
            continue
        seen[key] = index
        for field_name in ("input_per_mtok", "output_per_mtok"):
            value = row.get(field_name, 0)
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                problems.append({"row": index, "problem": "non-numeric price",
                                 "field": field_name, "value": value})
            elif value < 0:
                problems.append({"row": index, "problem": "negative price",
                                 "field": field_name, "value": value})
        context = row.get("context_window", 1)
        if not isinstance(context, int) or isinstance(context, bool) or context <= 0:
            problems.append({"row": index, "problem": "invalid context_window",
                             "value": context})
        quality = row.get("quality", 0.5)
        if not isinstance(quality, (int, float)) or not 0.0 <= float(quality) <= 1.0:
            problems.append({"row": index, "problem": "quality out of range",
                             "value": quality})
    if count == 0:
        problems.append({"row": None, "problem": "registry is empty"})
    return ValidationReport(not problems, problems)


def build_registry(rows: Iterable[Mapping[str, Any]], *,
                   reports: Optional[ValidationReport] = None) -> Registry:
    """Build a Registry from rows, refusing a set that fails validation."""
    materialised = list(rows)
    report = reports if reports is not None else validate_rows(materialised)
    if not report.ok:
        raise RegistryError("registry invalid: %s"
                            % "; ".join(row["problem"] for row in report.problems[:5]))
    return Registry(Model.from_row(row) for row in materialised)


def apply_overrides(registry: Registry,
                    overrides: Mapping[str, Mapping[str, Any]]) -> Tuple[Registry, List[Dict[str, Any]]]:
    """Return a new registry with declared models relabelled or disabled.

    Each override key must be ``provider/model``. Unknown keys and unknown fields
    are reported; the original registry is never mutated.
    """
    findings: List[Dict[str, Any]] = []
    rows: List[Dict[str, Any]] = [model.as_dict() for model in registry.all()]
    by_key = {row["provider"] + "/" + row["model"]: row for row in rows}
    for key, change in sorted(overrides.items()):
        if key not in by_key:
            findings.append({"key": key, "problem": "override names an undeclared model"})
            continue
        target = by_key[key]
        for field_name, value in change.items():
            if field_name not in ("quality", "enabled", "input_per_mtok",
                                  "output_per_mtok", "context_window"):
                findings.append({"key": key, "problem": "unknown override field",
                                 "field": field_name})
                continue
            target[field_name] = value
    try:
        rebuilt = Registry(Model.from_row(row) for row in rows)
    except (KeyError, ValueError) as exc:
        findings.append({"key": "*", "problem": "override produced an invalid model",
                         "detail": str(exc)})
        rebuilt = registry
    return rebuilt, findings


def provider_matrix(registry: Registry) -> Dict[str, List[Dict[str, Any]]]:
    """Provider -> sorted models, for the routing table view."""
    matrix: Dict[str, List[Dict[str, Any]]] = {}
    for model in registry.all():
        matrix.setdefault(model.provider, []).append(
            {"model": model.model, "enabled": model.enabled,
             "quality": model.quality,
             "input_per_mtok": model.input_per_mtok,
             "output_per_mtok": model.output_per_mtok})
    return {provider: sorted(rows, key=lambda row: row["model"])
            for provider, rows in sorted(matrix.items())}
