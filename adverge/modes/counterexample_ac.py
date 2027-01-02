"""Counterexample-driven AC (Part 9.2).

A counterexample must be resolved before the run can converge. An open
counterexample blocks convergence with its id.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List


class Counterexamples:
    def __init__(self) -> None:
        self._rows: List[Dict[str, Any]] = []

    def add(self, case_id: str, *, detail: str = "") -> Dict[str, Any]:
        if not case_id.strip():
            raise ValueError("case id is required")
        row = {"id": case_id, "detail": detail, "resolved": False}
        self._rows.append(row)
        return row

    def resolve(self, case_id: str) -> Dict[str, Any]:
        for row in self._rows:
            if row["id"] == case_id and not row["resolved"]:
                row["resolved"] = True
                return row
        raise KeyError("no open counterexample: %s" % case_id)

    def blocks(self) -> Dict[str, Any]:
        open_rows = [row["id"] for row in self._rows if not row["resolved"]]
        return {"open": open_rows, "blocks_convergence": bool(open_rows)}
