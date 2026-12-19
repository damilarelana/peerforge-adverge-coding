"""Approval records (Part 219, Part 283).

A human decision is a record with an actor, a scope, a reason, and an expiry.
Approval is fail-closed: an action without a live matching approval is denied,
and a rejection is never overwritten by a later request — a new approval must
name its own reason.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from adverge import timeutil


@dataclass
class Approval:
    id: str
    action: str
    scope: str
    actor: str
    reason: str
    granted: bool = True
    ts: str = field(default_factory=timeutil.iso)
    expires_at: str = ""

    def active(self, *, now: Optional[str] = None) -> bool:
        if not self.expires_at:
            return True
        return (now or timeutil.iso()) < self.expires_at

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


class ApprovalStore:
    def __init__(self, path: Path | str = "ledger/approvals.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, approval: Approval) -> Approval:
        if not approval.actor.strip() or not approval.reason.strip():
            raise ValueError("an approval needs an actor and a reason")
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(approval.as_dict(), sort_keys=True) + "\n")
        return approval

    def rows(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue
        return out

    def decide(self, *, action: str, scope: str = "",
               now: Optional[str] = None) -> Dict[str, Any]:
        """The latest live record for (action, scope) decides; nothing is denied."""
        matches = [row for row in self.rows()
                   if row.get("action") == action
                   and (not scope or row.get("scope") == scope)]
        if not matches:
            return {"allowed": False, "reason": "no approval on record"}
        latest = matches[-1]
        approval = Approval(**{key: latest[key] for key in (
            "id", "action", "scope", "actor", "reason", "granted", "ts",
            "expires_at") if key in latest})
        if not approval.active(now=now):
            return {"allowed": False, "reason": "approval expired",
                    "approval": approval.as_dict()}
        return {"allowed": bool(approval.granted),
                "reason": approval.reason, "approval": approval.as_dict()}

    def revoke(self, approval_id: str, *, actor: str, reason: str) -> Dict[str, Any]:
        if not actor.strip() or not reason.strip():
            raise ValueError("a revocation needs an actor and a reason")
        rows = self.rows()
        for row in rows:
            if row.get("id") == approval_id and row.get("granted"):
                row["granted"] = False
                row["reason"] = "%s (revoked by %s)" % (reason, actor)
                row["ts"] = timeutil.iso()
                self._rewrite(rows)
                return row
        raise ValueError("no live approval with id %s" % approval_id)

    def _rewrite(self, rows: List[Dict[str, Any]]) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
                       encoding="utf-8")
        tmp.replace(self.path)
