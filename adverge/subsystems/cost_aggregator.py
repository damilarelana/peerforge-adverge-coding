"""Cost aggregation (Part 125, Part 245).

Totals are sums over records that name their own price and token counts. A
record missing a cost contributes nothing to the total and is counted as
`incomplete`, so a total never silently under-reports.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Mapping


@dataclass
class Totals:
    records: int = 0
    complete: int = 0
    incomplete: int = 0
    cost_usd: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, record: Mapping[str, Any]) -> None:
        self.records += 1
        cost = record.get("cost_usd")
        if not isinstance(cost, (int, float)) or isinstance(cost, bool):
            self.incomplete += 1
            return
        self.complete += 1
        self.cost_usd = round(self.cost_usd + float(cost), 8)
        self.input_tokens += int(record.get("input_tokens", 0) or 0)
        self.output_tokens += int(record.get("output_tokens", 0) or 0)

    def as_dict(self) -> Dict[str, Any]:
        return {"records": self.records, "complete": self.complete,
                "incomplete": self.incomplete, "cost_usd": self.cost_usd,
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens}


def aggregate(records: Iterable[Mapping[str, Any]], *,
              group_by: str = "") -> Dict[str, Any]:
    """Total every record, optionally grouped by ``record[group_by]``."""
    total = Totals()
    groups: Dict[str, Totals] = {}
    for record in records:
        total.add(record)
        if group_by:
            key = str(record.get(group_by, "unknown"))
            groups.setdefault(key, Totals()).add(record)
    out: Dict[str, Any] = {"total": total.as_dict()}
    if group_by:
        out["groups"] = {key: value.as_dict()
                         for key, value in sorted(groups.items())}
    return out


def per_run(tasks: Mapping[str, Mapping[str, Any]]) -> List[Dict[str, Any]]:
    rows = []
    for task_id, record in sorted(tasks.items()):
        totals = Totals()
        totals.add({"cost_usd": record.get("cost_usd", 0),
                    "input_tokens": record.get("input_tokens", 0),
                    "output_tokens": record.get("output_tokens", 0)})
        rows.append({"task_id": task_id, **totals.as_dict()})
    return rows


def budget_state(spent_usd: float, cap_usd: float | None) -> Dict[str, Any]:
    if cap_usd is None:
        return {"state": "OK", "ratio": None}
    if cap_usd <= 0:
        raise ValueError("cap must be positive")
    ratio = round(float(spent_usd) / float(cap_usd), 4)
    state = "STOPPED" if ratio > 1.0 else "WARNING" if ratio >= 0.9 else "OK"
    return {"state": state, "ratio": ratio, "spent_usd": float(spent_usd),
            "cap_usd": float(cap_usd)}
