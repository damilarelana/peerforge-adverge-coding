"""Fork-flush manager (Part 325).

Keeps the set of live branches and refuses duplicate names. A closed branch is
kept in the record but cannot be resumed.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class Branch:
    name: str
    state: str = "live"


class BranchManager:
    def __init__(self) -> None:
        self._branches: Dict[str, Branch] = {}

    def open(self, name: str) -> Branch:
        if not name.strip():
            raise ValueError("branch name is required")
        if name in self._branches:
            raise ValueError("branch already exists: %s" % name)
        branch = Branch(name)
        self._branches[name] = branch
        return branch

    def close(self, name: str) -> Branch:
        branch = self._branches.get(name)
        if branch is None:
            raise KeyError("unknown branch: %s" % name)
        branch.state = "closed"
        return branch

    def live(self) -> List[str]:
        return sorted(name for name, branch in self._branches.items()
                      if branch.state == "live")
