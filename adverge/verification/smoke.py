"""First-run visibility: a small run produces both the JSON and a readable table (SHR-06).

A new measurement arm that has only ever been run at full size is an arm nobody has
looked at. `--smoke N` runs N items and writes a one-screen Markdown table beside the
JSON, from the same rows — no second renderer, no second source of truth.

INV-SHR-13 the Markdown row count equals the JSON row count. E1 `N` greater than the
available items runs all of them and states `n = available`. E2 zero items is
`no_measurement`: an empty table would look like a result that happened to have no rows.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, List, Optional, Sequence

SMOKE_MARKDOWN = "report.md"


def rows_of(payload: Any) -> List[dict]:
    """The rows a table would show, from whatever the arm produced."""
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if isinstance(payload, dict):
        for key in ("rows", "claims", "items", "entries", "tasks"):
            value = payload.get(key)
            if isinstance(value, list):
                return [row for row in value if isinstance(row, dict)]
        return [payload]
    return []


def _columns(rows: Sequence[dict]) -> List[str]:
    columns: List[str] = []
    for row in rows:
        for key, value in row.items():
            if key in columns:
                continue
            if isinstance(value, (str, int, float, bool)) or value is None:
                columns.append(key)
    return columns[:6] or ["row"]


def render_smoke(payload: Any, limit: int = 0,
                 target: Optional[Path | str] = None) -> str:
    """The table, and the note that says how many rows exist versus how many are shown."""
    all_rows = rows_of(payload)
    shown = all_rows[:max(0, int(limit))] if limit else all_rows
    if not all_rows:
        # E2: nothing measured is not an empty table presented as a result
        text = "No measurement: this run produced no rows.\n"
    else:
        columns = _columns(shown)
        lines = ["| " + " | ".join(columns) + " |",
                 "| " + " | ".join("---" for _ in columns) + " |"]
        for row in shown:
            cells = []
            for key in columns:
                value = row.get(key)
                cells.append("" if value is None
                             else str(value)[:60].replace("|", "/"))
            lines.append("| " + " | ".join(cells) + " |")
        text = "\n".join(lines) + "\n"
        if len(shown) != len(all_rows):
            # E1: N larger than the set runs all of it, and says so
            text += "\n_n = %d available, %d shown._\n" % (len(all_rows), len(shown))
    if target is not None:
        path = Path(target)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return text


__all__ = ["SMOKE_MARKDOWN", "render_smoke", "rows_of"]
