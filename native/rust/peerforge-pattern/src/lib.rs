// native/rust/peerforge-pattern/src/lib.rs
//! Pattern row-ranking kernel — parity with `analyzer.analyse(rows, minimum)`.
//! Preserves the original row objects, including unknown keys; only their order
//! changes. Empty input is an unobserved report, not an error.
#![forbid(unsafe_op_in_unsafe_fn)]

use peerforge_abi::{borrow, decode, envelope_err, envelope_ok, guard, PfBuf};
use serde::Deserialize;
use serde_json::{json, Map, Value};

#[derive(Deserialize)]
struct Request {
    #[serde(default)]
    rows: Vec<Map<String, Value>>,
    #[serde(default = "default_minimum")]
    minimum: i64,
}

fn default_minimum() -> i64 {
    2
}

/// `int(row.get("count", 0))` for the JSON types that occur in the corpus:
/// missing -> 0, bool -> 0/1, number -> truncate toward zero, numeric string -> parse.
/// `null` and non-numeric strings are rejected, matching Python's `TypeError`/`ValueError`.
fn count_of(row: &Map<String, Value>) -> Result<i64, String> {
    match row.get("count") {
        None => Ok(0),
        Some(Value::Bool(b)) => Ok(i64::from(*b)),
        Some(Value::Number(n)) => n
            .as_i64()
            .or_else(|| n.as_f64().map(|f| f.trunc() as i64))
            .ok_or_else(|| "count is not numeric".to_string()),
        Some(Value::String(s)) => s
            .trim()
            .parse::<i64>()
            .map_err(|_| format!("count {s:?} is not an integer")),
        Some(other) => Err(format!("count {other} is not an integer")),
    }
}

/// Python `round(x, 4)` — decimal rounding, ties to even.
fn round4(x: f64) -> f64 {
    let scaled = x * 1e4;
    let truncated = scaled.trunc();
    let frac = (scaled - truncated).abs();
    let rounded = if (frac - 0.5).abs() < 1e-9 {
        if (truncated as i64) % 2 == 0 {
            truncated
        } else {
            truncated + scaled.signum()
        }
    } else {
        scaled.round()
    };
    rounded / 1e4
}

fn analyse(rows: Vec<Map<String, Value>>, minimum: i64) -> Result<Value, String> {
    if minimum < 1 {
        return Err("minimum must be >= 1".to_string());
    }
    if rows.is_empty() {
        return Ok(json!({"observed": false, "dominant": null, "patterns": []}));
    }

    let mut items: Vec<(i64, String, Map<String, Value>)> = Vec::with_capacity(rows.len());
    for row in rows {
        let id = row
            .get("id")
            .ok_or_else(|| "row missing id".to_string())?;
        // The corpus uses string ids; a non-string id still gets a stable key for
        // ordering, while the original value is what `dominant` returns.
        let id_key = id
            .as_str()
            .map(str::to_owned)
            .unwrap_or_else(|| id.to_string());
        let count = count_of(&row)?;
        items.push((count, id_key, row));
    }

    let total: i64 = items.iter().map(|(count, _, _)| *count).sum();
    // Stable sort by (-count, id), exactly Python's sorted() key. Ties keep the
    // ascending id order the key specifies.
    items.sort_by(|a, b| b.0.cmp(&a.0).then_with(|| a.1.cmp(&b.1)));

    let top = &items[0];
    let dominant = if top.0 >= minimum {
        top.2.get("id").cloned().unwrap_or(Value::Null)
    } else {
        Value::Null
    };
    let share = if total != 0 {
        round4(top.0 as f64 / total as f64)
    } else {
        0.0
    };
    let patterns: Vec<Value> = items
        .into_iter()
        .map(|(_, _, row)| Value::Object(row))
        .collect();

    Ok(json!({
        "observed": true,
        "total": total,
        "patterns": patterns,
        "dominant": dominant,
        "share": share,
    }))
}

/// # Safety: `ptr` valid for `len` bytes.
#[no_mangle]
pub unsafe extern "C" fn pf_pattern_analyse(ptr: *const u8, len: usize) -> PfBuf {
    guard(|| {
        let text = match decode(unsafe { borrow(ptr, len) }) {
            Ok(t) => t,
            Err(_) => return envelope_err("ML_PARSE", "rows not utf-8"),
        };
        let req: Request = match serde_json::from_str(text) {
            Ok(r) => r,
            Err(e) => return envelope_err("ML_PARSE", &e.to_string()),
        };
        match analyse(req.rows, req.minimum) {
            Ok(value) => envelope_ok(&value),
            Err(e) if e.starts_with("minimum") => envelope_err("ML_RANGE", &e),
            Err(e) => envelope_err("ML_PARSE", &e),
        }
    })
}

#[no_mangle]
pub extern "C" fn peerforge_abi_version_pattern() -> u32 {
    peerforge_abi::PF_ABI_VERSION
}

/// # Safety: see peerforge_abi::free_buf.
#[no_mangle]
pub unsafe extern "C" fn peerforge_free_buf(buf: PfBuf) {
    drop(buf);
}

#[cfg(test)]
mod tests {
    use super::*;

    fn row(id: &str, count: i64) -> Map<String, Value> {
        let mut map = Map::new();
        map.insert("id".into(), json!(id));
        map.insert("count".into(), json!(count));
        map
    }

    #[test]
    fn empty_is_an_unobserved_report_without_total_or_share() {
        let v = analyse(vec![], 2).unwrap();
        assert_eq!(
            v,
            json!({"observed": false, "dominant": null, "patterns": []})
        );
        assert!(v.get("total").is_none());
        assert!(v.get("share").is_none());
    }

    #[test]
    fn ranks_by_count_then_id_and_keeps_unknown_keys() {
        let mut a = row("a", 3);
        a.insert("note".into(), json!("kept"));
        let v = analyse(vec![row("b", 3), a, row("c", 5)], 2).unwrap();
        assert_eq!(v["total"], json!(11));
        assert_eq!(v["dominant"], json!("c"));
        assert_eq!(v["share"], json!(0.4545)); // round(5/11, 4)
        let ids: Vec<String> = v["patterns"]
            .as_array()
            .unwrap()
            .iter()
            .map(|r| r["id"].as_str().unwrap().to_string())
            .collect();
        assert_eq!(ids, vec!["c", "a", "b"]);
        assert_eq!(v["patterns"][1]["note"], json!("kept"));
    }

    #[test]
    fn dominant_requires_minimum() {
        let v = analyse(vec![row("a", 1), row("b", 1)], 2).unwrap();
        assert_eq!(v["dominant"], Value::Null);
        assert_eq!(v["share"], json!(0.5));
    }

    #[test]
    fn minimum_below_one_is_rejected() {
        assert!(analyse(vec![row("a", 1)], 0).is_err());
    }

    #[test]
    fn zero_total_does_not_divide_by_zero() {
        let v = analyse(vec![row("a", 0), row("b", 0)], 2).unwrap();
        assert_eq!(v["total"], json!(0));
        assert_eq!(v["share"], json!(0.0));
        assert_eq!(v["dominant"], Value::Null);
    }

    #[test]
    fn missing_count_is_zero_and_missing_id_is_an_error() {
        let mut no_count = Map::new();
        no_count.insert("id".into(), json!("a"));
        assert_eq!(analyse(vec![no_count], 2).unwrap()["total"], json!(0));

        let mut no_id = Map::new();
        no_id.insert("count".into(), json!(3));
        assert!(analyse(vec![no_id], 2).is_err());
    }
}
