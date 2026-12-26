"""Blind-spot registry (Part 202).

A gap is recorded as an object, not a sentence in a transcript: kind, severity,
evidence, status, and who declared it. Closing a gap requires a reason and a
reference, so "resolved" is auditable.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from adverge import timeutil

KINDS = ("missing-capability", "unverified-claim", "known-defect", "spec-gap")
SEVERITIES = ("low", "medium", "high")
STATUSES = ("open", "closed", "accepted")


@dataclass
class BlindSpot:
    id: str
    kind: str
    severity: str
    statement: str
    evidence: str = ""
    status: str = "open"
    opened_at: str = field(default_factory=timeutil.iso)
    closed_at: str = ""
    reason: str = ""

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError("unknown kind: %s" % self.kind)
        if self.severity not in SEVERITIES:
            raise ValueError("unknown severity: %s" % self.severity)
        if self.status not in STATUSES:
            raise ValueError("unknown status: %s" % self.status)
        if not self.statement.strip():
            raise ValueError("a blind spot needs a statement")

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


class BlindSpotRegistry:
    def __init__(self, path: Path | str = "ledger/blind_spots.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def add(self, spot: BlindSpot) -> BlindSpot:
        existing = {row["id"] for row in self.rows()}
        if spot.id in existing:
            raise ValueError("blind spot already recorded: %s" % spot.id)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(spot.as_dict(), sort_keys=True) + "\n")
        return spot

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

    def close(self, spot_id: str, reason: str, *, reference: str = "") -> Dict[str, Any]:
        if not reason.strip():
            raise ValueError("closing a blind spot requires a reason")
        rows = self.rows()
        for row in rows:
            if row["id"] == spot_id and row["status"] == "open":
                row["status"] = "closed"
                row["reason"] = reason
                row["closed_at"] = timeutil.iso()
                if reference:
                    row["evidence"] = (row.get("evidence") or "") + " | " + reference
                self._rewrite(rows)
                return row
        raise ValueError("no open blind spot with id %s" % spot_id)

    def _rewrite(self, rows: Iterable[Dict[str, Any]]) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
                       encoding="utf-8")
        tmp.replace(self.path)

    def summary(self) -> Dict[str, Any]:
        rows = self.rows()
        by_status: Dict[str, int] = {}
        by_severity: Dict[str, int] = {}
        for row in rows:
            by_status[row["status"]] = by_status.get(row["status"], 0) + 1
            by_severity[row["severity"]] = by_severity.get(row["severity"], 0) + 1
        return {"total": len(rows), "by_status": dict(sorted(by_status.items())),
                "by_severity": dict(sorted(by_severity.items())),
                "open": by_status.get("open", 0)}
