"""Anti-slop debt ledger (Part 129, Part 246).

Every anti-slop finding (a tautological test, dead branch, speculative
generality) is recorded once, with a stable id derived from rule + evidence.
The ledger is append-only and the score is a weighted count, so "debt" is a
number a reviewer can reproduce, not an adjective.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping

from adverge import timeutil

WEIGHTS = {"low": 1, "medium": 3, "high": 8}


class DebtLedger:
    def __init__(self, path: Path | str = "ledger/ponytail_debt.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def add(self, rule: str, evidence: str, *, severity: str = "medium",
            source: str = "") -> Dict[str, Any]:
        if severity not in WEIGHTS:
            raise ValueError("unknown severity: %s" % severity)
        if not str(rule).strip():
            raise ValueError("rule is required")
        digest = hashlib.sha256(("%s|%s" % (rule, evidence)).encode()).hexdigest()[:16]
        for existing in self.entries():
            if existing.get("id") == digest:
                return existing
        row = {"id": digest, "ts": timeutil.iso(), "rule": str(rule),
               "severity": severity, "evidence": str(evidence)[:300],
               "source": str(source)}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
        return row

    def entries(self) -> List[Dict[str, Any]]:
        if not self.path.exists():
            return []
        rows = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
        return rows

    def add_objections(self, objections: Iterable[Mapping[str, Any]]) -> int:
        added = 0
        for row in objections:
            rule = str(row.get("lens", "critique")) + ":" + str(row.get("problem", "issue"))
            self.add(rule, str(row.get("evidence", "")),
                     severity=str(row.get("severity", "medium")),
                     source=str(row.get("target_agent", "")))
            added += 1
        return added

    def summary(self) -> Dict[str, Any]:
        rows = self.entries()
        by_rule: Dict[str, int] = {}
        by_severity: Dict[str, int] = {}
        score = 0
        for row in rows:
            by_rule[row["rule"]] = by_rule.get(row["rule"], 0) + 1
            by_severity[row["severity"]] = by_severity.get(row["severity"], 0) + 1
            score += WEIGHTS.get(row["severity"], 1)
        return {"items": len(rows), "score": score,
                "by_rule": dict(sorted(by_rule.items())),
                "by_severity": dict(sorted(by_severity.items()))}
