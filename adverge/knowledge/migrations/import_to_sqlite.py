"""JSONL to SQLite import (Part 123).

Idempotent by primary key: re-importing the same record updates it rather than
duplicating it. A malformed line is counted and skipped; the import does not
abort the whole file because of one bad record, and it does not pretend the
line was imported.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional


def import_jsonl(source: Path | str, database: Path | str, *,
                 table: str = "records", key: str = "id") -> Dict[str, Any]:
    if not table.replace("_", "").isalnum():
        raise ValueError("invalid table name: %s" % table)
    text = Path(source).read_text(encoding="utf-8")
    rows: List[Dict[str, Any]] = []
    malformed = 0
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except ValueError:
            malformed += 1
            continue
        if not isinstance(payload, dict) or key not in payload:
            malformed += 1
            continue
        rows.append(payload)
    target = Path(database)
    target.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(target))
    try:
        connection.execute('CREATE TABLE IF NOT EXISTS "%s" (id TEXT PRIMARY KEY, '
                           'body TEXT NOT NULL)' % table)
        inserted = 0
        for row in rows:
            body = json.dumps({k: v for k, v in row.items() if k != key},
                              sort_keys=True)
            cursor = connection.execute(
                'INSERT INTO "%s" (id, body) VALUES (?, ?) '
                'ON CONFLICT(id) DO UPDATE SET body=excluded.body' % table,
                (str(row[key]), body))
            inserted += 1 if cursor.rowcount else 0
        connection.commit()
        total = connection.execute('SELECT COUNT(*) FROM "%s"' % table).fetchone()[0]
    finally:
        connection.close()
    return {"source": str(source), "database": str(database), "table": table,
            "parsed": len(rows), "malformed": malformed, "upserted": inserted,
            "stored": int(total)}


def rows(database: Path | str, *, table: str = "records",
         limit: int = 100) -> List[Dict[str, Any]]:
    connection = sqlite3.connect(str(database))
    try:
        cursor = connection.execute(
            'SELECT id, body FROM "%s" ORDER BY id LIMIT ?' % table,
            (max(1, min(int(limit), 1000)),))
        out = []
        for ident, body in cursor.fetchall():
            payload = json.loads(body)
            payload["id"] = ident
            out.append(payload)
        return out
    finally:
        connection.close()
