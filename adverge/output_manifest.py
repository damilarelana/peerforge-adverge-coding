# adverge/output_manifest.py
"""Shared final-output artifact manifest contract.

A final-output item is self-describing before a canvas/save path touches it:
title, caption, alt text, source, provenance, status and (when built) sha256.
This is the sibling-side contract for the cross-repo media/canvas programme;
product-specific renderers map their own output into it.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping

REQUIRED = ("id", "kind", "mime", "title", "caption", "alt", "source",
            "provenance", "status")
KINDS = ("document", "diagram", "chart", "workbook", "image", "animation",
         "video", "html", "interactive", "figure")
STATUSES = ("planned", "built", "unavailable", "failed")


@dataclass
class Artifact:
    id: str
    kind: str
    mime: str
    title: str
    caption: str
    alt: str
    source: Dict[str, Any] = field(default_factory=dict)
    provenance: Dict[str, Any] = field(default_factory=dict)
    status: str = "planned"
    path: str = ""
    bytes: int = 0
    sha256: str = ""
    licence: str = "unknown"

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


def validate(row: Mapping[str, Any] | Artifact) -> Dict[str, Any]:
    if isinstance(row, Artifact):
        row = row.as_dict()
    if not isinstance(row, Mapping):
        return {"ok": False, "errors": ["artifact is not an object"]}
    errors: List[str] = []
    for name in REQUIRED:
        value = row.get(name)
        if name in ("source", "provenance"):
            if not isinstance(value, Mapping) or not value:
                errors.append(name + " must be a non-empty object")
        elif value is None or str(value).strip() == "":
            errors.append(name + " is required")
    if row.get("kind") not in KINDS:
        errors.append("kind is not a known artifact kind")
    if row.get("status") not in STATUSES:
        errors.append("status is not a known artifact status")
    if row.get("status") == "built" and not row.get("sha256"):
        errors.append("built artifact has no sha256")
    return {"ok": not errors, "errors": errors}
