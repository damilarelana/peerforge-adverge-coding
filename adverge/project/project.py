"""Project registry (Part 205).

A project is an id, a name, and a root directory. Paths resolve inside that
root; a project never points outside itself. Retiring keeps the record so old
runs still name a real project.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from adverge import timeutil
from adverge.security.host_enforcement import resolve_within


class ProjectError(ValueError):
    """Invalid project or unknown id."""


@dataclass
class Project:
    id: str
    name: str
    root: Path
    created_at: str = field(default_factory=timeutil.iso)
    status: str = "active"
    meta: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id or not self.name:
            raise ProjectError("project id and name are required")
        self.root = Path(self.root).resolve()
        if not self.root.is_dir():
            raise ProjectError("project root does not exist: %s" % self.root)

    def resolve(self, path: Path | str) -> Path:
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = self.root / candidate
        return resolve_within(candidate, [self.root])

    def as_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "name": self.name, "root": str(self.root),
                "created_at": self.created_at, "status": self.status,
                "meta": dict(self.meta)}


class ProjectRegistry:
    def __init__(self):
        self._projects: Dict[str, Project] = {}

    def add(self, project: Project) -> Project:
        if project.id in self._projects:
            raise ProjectError("project already registered: %s" % project.id)
        self._projects[project.id] = project
        return project

    def get(self, project_id: str) -> Optional[Project]:
        return self._projects.get(project_id)

    def require(self, project_id: str) -> Project:
        project = self.get(project_id)
        if project is None:
            raise ProjectError("unknown project: %s" % project_id)
        return project

    def retire(self, project_id: str, reason: str) -> Project:
        project = self.require(project_id)
        if not reason.strip():
            raise ProjectError("a retirement reason is required")
        project.status = "retired"
        project.meta["retired_reason"] = reason
        return project

    def list(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        rows = [project.as_dict() for project in self._projects.values()
                if status is None or project.status == status]
        return sorted(rows, key=lambda row: row["id"])

    def counts(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for project in self._projects.values():
            counts[project.status] = counts.get(project.status, 0) + 1
        return dict(sorted(counts.items()))