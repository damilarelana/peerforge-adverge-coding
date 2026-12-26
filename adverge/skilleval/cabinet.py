"""Skill cabinet (Part 64, Part 65).

A bounded store of evaluated skills. Adding a skill runs tier 1 and tier 2 first;
a skill that fails either is recorded as rejected, not silently accepted.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from adverge import timeutil
from adverge.skilleval.tier1_validate import validate as tier1
from adverge.skilleval.tier2_dedup import dedupe as tier2


class CabinetError(ValueError):
    """The skill cannot be stored as requested."""


class SkillCabinet:
    def __init__(self, *, max_skills: int = 200):
        if max_skills < 1:
            raise ValueError("max_skills must be >= 1")
        self.max_skills = max_skills
        self._skills: Dict[str, Dict[str, Any]] = {}
        self.rejected: List[Dict[str, Any]] = []

    def add(self, record: Dict[str, Any], *, status: str = "candidate") -> Dict[str, Any]:
        check1 = tier1(record)
        if not check1["ok"]:
            self.rejected.append({"record": record.get("name", ""),
                                  "tier": 1, "errors": check1["errors"]})
            raise CabinetError("tier 1 failed: %s" % "; ".join(check1["errors"]))
        check2 = tier2(record, self._skills.values())
        if not check2["ok"]:
            self.rejected.append({"record": record.get("name", ""),
                                  "tier": 2, "decision": check2["decision"],
                                  "match": check2["match"]})
            raise CabinetError("tier 2 %s with %s"
                               % (check2["decision"], check2["match"]))
        if len(self._skills) >= self.max_skills:
            raise CabinetError("cabinet full (%d)" % self.max_skills)
        stored = dict(record, status=status, added_at=timeutil.iso(),
                      tier1=check1, tier2=check2)
        self._skills[str(record["name"])] = stored
        return stored

    def get(self, name: str) -> Optional[Dict[str, Any]]:
        return self._skills.get(name)

    def list(self, status: Optional[str] = None) -> List[Dict[str, Any]]:
        rows = [row for row in self._skills.values()
                if status is None or row.get("status") == status]
        return sorted(rows, key=lambda row: str(row.get("name")))

    def promote(self, name: str) -> Dict[str, Any]:
        skill = self._skills.get(name)
        if skill is None:
            raise CabinetError("unknown skill: %s" % name)
        skill["status"] = "active"
        return skill

    def retire(self, name: str, reason: str) -> Dict[str, Any]:
        skill = self._skills.get(name)
        if skill is None:
            raise CabinetError("unknown skill: %s" % name)
        if not reason.strip():
            raise CabinetError("a retirement reason is required")
        skill["status"] = "retired"
        skill["retired_reason"] = reason
        return skill

    def counts(self) -> Dict[str, int]:
        counts: Dict[str, int] = {}
        for row in self._skills.values():
            status = str(row.get("status", "candidate"))
            counts[status] = counts.get(status, 0) + 1
        return dict(sorted(counts.items()))