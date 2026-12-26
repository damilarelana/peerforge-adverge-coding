import json
import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from adverge import timeutil

try:
    from adverge.native.trace_db import _NativeTrace
except ImportError:                                  # native package absent
    _NativeTrace = None

MAX_LIMIT = 500


class TraceDB:
    def __init__(self, path: Path | str | None = None):
        if path is None:
            from adverge.state_paths import memory_dir

            path = memory_dir("adverge/memory") / "traces.db"
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._db = sqlite3.connect(str(self.path), check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.execute("""
                CREATE TABLE IF NOT EXISTS traces (
                    task_id TEXT NOT NULL,
                    seq INTEGER NOT NULL,
                    ts TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    PRIMARY KEY (task_id, seq)
                )""")
            self._db.execute(
                "CREATE INDEX IF NOT EXISTS traces_kind ON traces (task_id, kind)")
            self._db.commit()
        self._native = _NativeTrace(self.path) if _NativeTrace else None
        if self._native is not None and not self._native.available():
            self._native = None

    def _insert_sqlite(self, task_id: str, kind: str, payload: Dict[str, Any]) -> int:
        with self._lock:
            row = self._db.execute(
                "SELECT COALESCE(MAX(seq), 0) + 1 AS next FROM traces WHERE task_id=?",
                (task_id,)).fetchone()
            seq = int(row["next"])
            self._db.execute(
                "INSERT INTO traces (task_id, seq, ts, kind, payload) VALUES (?,?,?,?,?)",
                (task_id, seq, timeutil.iso(), kind,
                 json.dumps(payload, sort_keys=True)))
            self._db.commit()
            return seq

    def insert(self, task_id: str, kind: str, payload: Dict[str, Any]) -> int:
        if self._native is not None:
            with self._lock:                      # same lock as the SQLite path
                seq = self._native.insert(
                    task_id, kind, timeutil.iso(),
                    json.dumps(payload, sort_keys=True))
            if seq > 0:
                return seq
        return self._insert_sqlite(task_id, kind, payload)

    def insert_many(self, task_id: str, rows: Iterable[tuple[str, Dict[str, Any]]]) -> int:
        rows = list(rows)
        if self._native is not None:
            prepared = [(kind, timeutil.iso(), json.dumps(payload, sort_keys=True))
                        for kind, payload in rows]
            with self._lock:
                written = self._native.insert_many(task_id, prepared)
            if written >= 0:
                return written
        count = 0
        for kind, payload in rows:
            self._insert_sqlite(task_id, kind, payload)
            count += 1
        return count

    def query(self, task_id: str, *, limit: int = 100,
              kind: Optional[str] = None) -> List[Dict[str, Any]]:
        limit = max(1, min(int(limit), MAX_LIMIT))
        if self._native is not None:
            with self._lock:
                rows = self._native.query(task_id, limit, kind)
            if rows is not None:
                return rows
        sql = "SELECT seq, ts, kind, payload FROM traces WHERE task_id=?"
        args: List[Any] = [task_id]
        if kind:
            sql += " AND kind=?"
            args.append(kind)
        sql += " ORDER BY seq ASC LIMIT ?"
        args.append(limit)
        with self._lock:
            rows = self._db.execute(sql, args).fetchall()
        return [{"seq": row["seq"], "ts": row["ts"], "kind": row["kind"],
                 "payload": json.loads(row["payload"])} for row in rows]

    def count(self, task_id: str) -> int:
        if self._native is not None:
            with self._lock:
                n = self._native.count(task_id)
            if n >= 0:
                return n
        with self._lock:
            row = self._db.execute(
                "SELECT COUNT(*) AS n FROM traces WHERE task_id=?",
                (task_id,)).fetchone()
            return int(row["n"])

    def close(self) -> None:
        with self._lock:
            if self._native is not None:
                self._native.close()
            self._db.close()
