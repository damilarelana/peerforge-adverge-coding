"""Data export (Part 123).

Writes rows as CSV with quoted fields. A row whose keys differ from the header is
refused rather than silently shifted.
"""
from __future__ import annotations

import csv
import io
from typing import Any, Dict, Iterable, List


def to_csv(rows: Iterable[Dict[str, Any]], *, columns: List[str]) -> str:
    if not columns:
        raise ValueError("columns are required")
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction="raise")
    writer.writeheader()
    count = 0
    for row in rows:
        missing = [column for column in columns if column not in row]
        if missing:
            raise ValueError("row missing columns: %s" % missing)
        writer.writerow({column: row[column] for column in columns})
        count += 1
    return buffer.getvalue()
