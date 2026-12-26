// native/rust/peerforge-trace/src/lib.rs
//! Drop-in for the executable surface of `adverge/memory/trace_db.py`.
//! Schema, primary key, index, `ORDER BY seq`, `LIMIT` clamp and per-task
//! `MAX(seq)+1` allocation are identical to the Python `TraceDB`.
//! No FTS table, no search, no stats: the tree store has none.
#![forbid(unsafe_op_in_unsafe_fn)]

use once_cell::sync::Lazy;
use peerforge_abi::{borrow, decode, envelope_err, envelope_ok, guard, PfBuf};
use rusqlite::{params, Connection};
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::sync::Mutex;

/// Mirror of `adverge.memory.trace_db.MAX_LIMIT`.
pub const MAX_LIMIT: i64 = 500;

const SCHEMA: &str = "
    CREATE TABLE IF NOT EXISTS traces (
        task_id TEXT NOT NULL,
        seq INTEGER NOT NULL,
        ts TEXT NOT NULL,
        kind TEXT NOT NULL,
        payload TEXT NOT NULL,
        PRIMARY KEY (task_id, seq)
    );
    CREATE INDEX IF NOT EXISTS traces_kind ON traces (task_id, kind);
";

static DB: Lazy<Mutex<HashMap<u64, Connection>>> = Lazy::new(|| Mutex::new(HashMap::new()));
static NEXT: Lazy<Mutex<u64>> = Lazy::new(|| Mutex::new(1));

#[derive(Deserialize)]
struct BatchRow {
    kind: String,
    ts: String,
    /// Already serialised with `json.dumps(payload, sort_keys=True)` by the caller.
    payload: String,
}

#[derive(Serialize)]
struct QueryRow {
    seq: i64,
    ts: String,
    kind: String,
    payload: serde_json::Value,
}

fn map_row(r: &rusqlite::Row<'_>) -> rusqlite::Result<QueryRow> {
    let payload: String = r.get(3)?;
    Ok(QueryRow {
        seq: r.get(0)?,
        ts: r.get(1)?,
        kind: r.get(2)?,
        // `TraceDB.query` calls `json.loads`; a row written by the Python path is
        // always valid JSON, so `Null` is only a defensive fallback.
        payload: serde_json::from_str(&payload).unwrap_or(serde_json::Value::Null),
    })
}

fn next_handle() -> u64 {
    let mut n = lock(&NEXT);
    let h = *n;
    *n += 1;
    h
}

fn lock<T>(m: &Mutex<T>) -> std::sync::MutexGuard<'_, T> {
    m.lock().unwrap_or_else(|e| e.into_inner()) // ABI rule 3: recover, never propagate poisoning
}

/// # Safety: `path_ptr` valid for `path_len` bytes.
#[no_mangle]
pub unsafe extern "C" fn pf_trace_open(path_ptr: *const u8, path_len: usize) -> i64 {
    let path = match decode(unsafe { borrow(path_ptr, path_len) }) {
        Ok(p) => p,
        Err(_) => return -1,
    };
    match Connection::open(path) {
        Ok(conn) => {
            // Match `sqlite3.connect(timeout=5.0)`, the Python store's default.
            let _ = conn.busy_timeout(std::time::Duration::from_millis(5000));
            if conn.execute_batch(SCHEMA).is_err() {
                return -2;
            }
            let handle = next_handle();
            lock(&DB).insert(handle, conn);
            handle as i64
        }
        Err(_) => -3,
    }
}

/// Insert one row. Returns the per-task sequence number, or a negative code.
///
/// # Safety: each `*_ptr` is valid for its paired length.
#[no_mangle]
pub unsafe extern "C" fn pf_trace_insert(
    handle: u64,
    task_ptr: *const u8, task_len: usize,
    kind_ptr: *const u8, kind_len: usize,
    ts_ptr: *const u8, ts_len: usize,
    payload_ptr: *const u8, payload_len: usize,
) -> i64 {
    let task = match decode(unsafe { borrow(task_ptr, task_len) }) { Ok(v) => v, Err(_) => return -1 };
    let kind = match decode(unsafe { borrow(kind_ptr, kind_len) }) { Ok(v) => v, Err(_) => return -1 };
    let ts = match decode(unsafe { borrow(ts_ptr, ts_len) }) { Ok(v) => v, Err(_) => return -1 };
    let payload = match decode(unsafe { borrow(payload_ptr, payload_len) }) { Ok(v) => v, Err(_) => return -1 };

    let guard = lock(&DB);
    let conn = match guard.get(&handle) { Some(c) => c, None => return -3 };
    let tx = match conn.unchecked_transaction() { Ok(t) => t, Err(_) => return -4 };
    let seq: i64 = match tx.query_row(
        "SELECT COALESCE(MAX(seq), 0) + 1 FROM traces WHERE task_id = ?1",
        params![task],
        |r| r.get(0),
    ) {
        Ok(v) => v,
        Err(_) => return -5,
    };
    if tx.execute(
        "INSERT INTO traces (task_id, seq, ts, kind, payload) VALUES (?1, ?2, ?3, ?4, ?5)",
        params![task, seq, ts, kind, payload],
    ).is_err() {
        return -6;
    }
    if tx.commit().is_err() {
        return -7;
    }
    seq
}

/// Insert many rows for one task in a single transaction. All-or-nothing:
/// any failure rolls the whole batch back, unlike the Python `insert_many`,
/// which commits row by row and can leave a prefix. Returns rows written, or a
/// negative code.
///
/// # Safety: `task_ptr` and `json_ptr` valid for their paired lengths.
#[no_mangle]
pub unsafe extern "C" fn pf_trace_insert_batch(
    handle: u64,
    task_ptr: *const u8, task_len: usize,
    json_ptr: *const u8, json_len: usize,
) -> i64 {
    let task = match decode(unsafe { borrow(task_ptr, task_len) }) { Ok(v) => v, Err(_) => return -1 };
    let text = match decode(unsafe { borrow(json_ptr, json_len) }) { Ok(v) => v, Err(_) => return -1 };
    let rows: Vec<BatchRow> = match serde_json::from_str(text) { Ok(v) => v, Err(_) => return -2 };

    let guard = lock(&DB);
    let conn = match guard.get(&handle) { Some(c) => c, None => return -3 };
    let tx = match conn.unchecked_transaction() { Ok(t) => t, Err(_) => return -4 };

    let mut seq: i64 = match tx.query_row(
        "SELECT COALESCE(MAX(seq), 0) FROM traces WHERE task_id = ?1",
        params![task],
        |r| r.get(0),
    ) {
        Ok(v) => v,
        Err(_) => return -5,
    };

    {
        let mut stmt = match tx.prepare_cached(
            "INSERT INTO traces (task_id, seq, ts, kind, payload) VALUES (?1, ?2, ?3, ?4, ?5)",
        ) {
            Ok(s) => s,
            Err(_) => return -6,
        };
        for row in &rows {
            seq += 1;
            if stmt.execute(params![task, seq, row.ts, row.kind, row.payload]).is_err() {
                return -7; // `stmt` then `tx` drop; the transaction rolls back
            }
        }
    }
    if tx.commit().is_err() {
        return -8;
    }
    rows.len() as i64
}

/// Bounded query. Always filtered by `task_id`, ordered by `seq`, `limit`
/// clamped to `[1, MAX_LIMIT]` exactly like `TraceDB.query`. An empty `kind`
/// means "all kinds"; a non-empty one adds `AND kind = ?`.
///
/// # Safety: `task_ptr` and `kind_ptr` valid for their paired lengths.
#[no_mangle]
pub unsafe extern "C" fn pf_trace_query(
    handle: u64,
    task_ptr: *const u8, task_len: usize,
    limit: i64,
    kind_ptr: *const u8, kind_len: usize,
) -> PfBuf {
    guard(|| {
        let task = match decode(unsafe { borrow(task_ptr, task_len) }) {
            Ok(v) => v, Err(_) => return envelope_err("ML_PARSE", "task_id not utf-8"),
        };
        let kind = match decode(unsafe { borrow(kind_ptr, kind_len) }) {
            Ok(v) => v, Err(_) => return envelope_err("ML_PARSE", "kind not utf-8"),
        };
        let limit = limit.clamp(1, MAX_LIMIT);
        let guard = lock(&DB);
        let conn = match guard.get(&handle) {
            Some(c) => c, None => return envelope_err("ML_BAD_HANDLE", "trace handle not open"),
        };

        let mut results: Vec<QueryRow> = Vec::new();
        if kind.is_empty() {
            let mut stmt = match conn.prepare(
                "SELECT seq, ts, kind, payload FROM traces \
                 WHERE task_id = ?1 ORDER BY seq ASC LIMIT ?2",
            ) {
                Ok(s) => s, Err(e) => return envelope_err("ML_DB", &e.to_string()),
            };
            let rows = match stmt.query_map(params![task, limit], map_row) {
                Ok(rows) => rows,
                Err(e) => return envelope_err("ML_DB", &e.to_string()),
            };
            for row in rows.filter_map(Result::ok) { results.push(row); }
        } else {
            let mut stmt = match conn.prepare(
                "SELECT seq, ts, kind, payload FROM traces \
                 WHERE task_id = ?1 AND kind = ?3 ORDER BY seq ASC LIMIT ?2",
            ) {
                Ok(s) => s, Err(e) => return envelope_err("ML_DB", &e.to_string()),
            };
            let rows = match stmt.query_map(params![task, limit, kind], map_row) {
                Ok(rows) => rows,
                Err(e) => return envelope_err("ML_DB", &e.to_string()),
            };
            for row in rows.filter_map(Result::ok) { results.push(row); }
        }
        envelope_ok(&results)
    })
}

/// # Safety: `task_ptr` valid for `task_len` bytes.
#[no_mangle]
pub unsafe extern "C" fn pf_trace_count(
    handle: u64,
    task_ptr: *const u8, task_len: usize,
) -> i64 {
    let task = match decode(unsafe { borrow(task_ptr, task_len) }) { Ok(v) => v, Err(_) => return -1 };
    let guard = lock(&DB);
    let conn = match guard.get(&handle) { Some(c) => c, None => return -3 };
    match conn.query_row(
        "SELECT COUNT(*) FROM traces WHERE task_id = ?1",
        params![task],
        |r| r.get(0),
    ) {
        Ok(v) => v,
        Err(_) => -4,
    }
}

#[no_mangle]
pub extern "C" fn pf_trace_close(handle: u64) {
    lock(&DB).remove(&handle);
}

#[no_mangle]
pub extern "C" fn peerforge_abi_version_trace() -> u32 { peerforge_abi::PF_ABI_VERSION }

/// # Safety: see peerforge_abi::free_buf.
#[no_mangle]
pub unsafe extern "C" fn peerforge_free_buf(buf: PfBuf) { drop(buf); }

#[cfg(test)]
mod tests {
    use super::*;

    fn open() -> (u64, std::path::PathBuf) {
        let dir = std::env::temp_dir().join(format!(
            "pf_trace_test_{}_{}", std::process::id(), next_handle()));
        std::fs::create_dir_all(&dir).unwrap();
        let path = dir.join("trace.db");
        let p = path.to_string_lossy().to_string();
        let h = unsafe { pf_trace_open(p.as_ptr(), p.len()) } as u64;
        assert!(h > 0);
        (h, dir)
    }

    fn insert(h: u64, task: &str, kind: &str, ts: &str, payload: &str) -> i64 {
        unsafe {
            pf_trace_insert(
                h, task.as_ptr(), task.len(), kind.as_ptr(), kind.len(),
                ts.as_ptr(), ts.len(), payload.as_ptr(), payload.len(),
            )
        }
    }

    fn query(h: u64, task: &str, limit: i64, kind: &str) -> serde_json::Value {
        let b = unsafe {
            pf_trace_query(h, task.as_ptr(), task.len(), limit, kind.as_ptr(), kind.len())
        };
        let v = serde_json::from_slice(&unsafe { std::slice::from_raw_parts(b.ptr, b.len) }).unwrap();
        unsafe { peerforge_free_buf(b) };
        v
    }

    #[test]
    fn roundtrip_sequence_and_order() {
        let (h, dir) = open();
        assert_eq!(insert(h, "t1", "start", "2026-01-01T00:00:00Z", r#"{"n":1}"#), 1);
        assert_eq!(insert(h, "t1", "step", "2026-01-01T00:00:01Z", r#"{"n":2}"#), 2);
        let v = query(h, "t1", 100, "");
        assert_eq!(v["ok"], serde_json::json!(true));
        let rows = v["data"].as_array().unwrap();
        assert_eq!(rows.len(), 2);
        assert_eq!(rows[0]["seq"], serde_json::json!(1));
        assert_eq!(rows[1]["payload"]["n"], serde_json::json!(2));
        assert_eq!(unsafe { pf_trace_count(h, b"t1".as_ptr(), 2) }, 2);
        pf_trace_close(h);
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn tasks_do_not_leak_into_each_other() {
        let (h, dir) = open();
        insert(h, "a", "k", "2026-01-01T00:00:00Z", "{}");
        insert(h, "b", "k", "2026-01-01T00:00:00Z", "{}");
        assert_eq!(query(h, "a", 100, "")["data"].as_array().unwrap().len(), 1);
        assert_eq!(query(h, "b", 100, "")["data"].as_array().unwrap().len(), 1);
        pf_trace_close(h);
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn limit_is_clamped_to_max_limit() {
        let (h, dir) = open();
        for i in 0..3 {
            insert(h, "t", "k", "2026-01-01T00:00:00Z", &format!("{{\"i\":{i}}}"));
        }
        // A limit below 1 becomes 1, not an error and not zero rows.
        assert_eq!(query(h, "t", 0, "")["data"].as_array().unwrap().len(), 1);
        // A limit above MAX_LIMIT is clamped, never rejected.
        assert_eq!(query(h, "t", 10_000, "")["data"].as_array().unwrap().len(), 3);
        pf_trace_close(h);
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn kind_filter_and_batch_sequence() {
        let (h, dir) = open();
        let rows = r#"[{"kind":"a","ts":"2026-01-01T00:00:00Z","payload":"{}"},
                      {"kind":"b","ts":"2026-01-01T00:00:01Z","payload":"{}"},
                      {"kind":"a","ts":"2026-01-01T00:00:02Z","payload":"{}"}]"#;
        assert_eq!(unsafe {
            pf_trace_insert_batch(h, b"t".as_ptr(), 1, rows.as_ptr(), rows.len())
        }, 3);
        assert_eq!(query(h, "t", 100, "a")["data"].as_array().unwrap().len(), 2);
        // The next single insert continues the batch's sequence.
        assert_eq!(insert(h, "t", "c", "2026-01-01T00:00:03Z", "{}"), 4);
        pf_trace_close(h);
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn malformed_batch_is_all_or_nothing() {
        let (h, dir) = open();
        insert(h, "t", "k", "2026-01-01T00:00:00Z", "{}");
        // Second element is not an object with the required fields.
        let bad = r#"[{"kind":"a","ts":"x","payload":"{}"},{"kind":42}]"#;
        assert!(unsafe {
            pf_trace_insert_batch(h, b"t".as_ptr(), 1, bad.as_ptr(), bad.len())
        } < 0);
        // Nothing from the failed batch was committed.
        assert_eq!(query(h, "t", 100, "")["data"].as_array().unwrap().len(), 1);
        pf_trace_close(h);
        let _ = std::fs::remove_dir_all(&dir);
    }
}
