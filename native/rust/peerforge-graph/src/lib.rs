// native/rust/peerforge-graph/src/lib.rs
//! Real tree kernels for `adverge/swarm/`:
//!   pf_graph_analyse   -> swarm_graph.analyse(nodes, edges)
//!   pf_graph_signature -> structural_convergence.signature(text)
//!   pf_graph_report    -> structural_convergence.report(outputs, threshold)
//! The Part 144 §144.4 centrality kernel lives in `centrality.rs` (feature "part144",
//! off by default) because no v9.10 tree module calls it.
#![forbid(unsafe_op_in_unsafe_fn)]

use peerforge_abi::{borrow, decode, envelope_err, envelope_ok, guard, PfBuf};
use serde::Deserialize;
use serde_json::{json, Value};
use std::collections::BTreeMap;

// ---------- swarm_graph.analyse(nodes, edges) ----------

#[derive(Deserialize)]
struct AnalyseRequest {
    #[serde(default)]
    nodes: Vec<String>,
    #[serde(default)]
    edges: Vec<SwarmEdge>,
}

#[derive(Deserialize)]
struct SwarmEdge {
    from: String,
    to: String,
}

/// Deduplicate + sort node names; count fan-out/fan-in only for declared endpoints;
/// `edges` counts every edge, including edges that name an undeclared endpoint.
/// `isolated` is a node with both counts zero. Matches `swarm_graph.analyse` exactly.
fn swarm_analyse(req: &AnalyseRequest) -> Value {
    let mut names: Vec<String> = req.nodes.clone();
    names.sort();
    names.dedup();

    let mut fan_out: BTreeMap<String, usize> = names.iter().map(|n| (n.clone(), 0)).collect();
    let mut fan_in = fan_out.clone();
    for edge in &req.edges {
        if let Some(slot) = fan_out.get_mut(&edge.from) {
            *slot += 1;
        }
        if let Some(slot) = fan_in.get_mut(&edge.to) {
            *slot += 1;
        }
    }

    let isolated: Vec<&String> = names
        .iter()
        .filter(|name| fan_in[*name] == 0 && fan_out[*name] == 0)
        .collect();

    json!({
        "nodes": names.len(),
        "edges": req.edges.len(),
        "fan_out": fan_out,
        "fan_in": fan_in,
        "isolated": isolated,
    })
}

// ---------- structural_convergence.signature / report ----------

#[derive(Deserialize)]
struct SignatureRequest {
    text: String,
}

#[derive(Deserialize)]
struct ReportRequest {
    #[serde(default)]
    outputs: BTreeMap<String, String>,
    #[serde(default = "default_threshold")]
    threshold: f64,
}

fn default_threshold() -> f64 {
    0.7
}

/// Python `str.splitlines()`: `\n`, `\r`, `\r\n`, `\v`, `\f`, `\x1c`-`\x1e`,
/// `U+0085`, `U+2028`, `U+2029`. Rust `str::lines()` only knows `\n`/`\r\n`, so the
/// kernel carries the full set to stay byte-compatible on exotic input.
fn py_splitlines(text: &str) -> Vec<&str> {
    let mut out = Vec::new();
    let mut start = 0usize;
    let mut chars = text.char_indices().peekable();
    while let Some((i, c)) = chars.next() {
        let boundary = matches!(
            c,
            '\n' | '\r'
                | '\u{0b}'
                | '\u{0c}'
                | '\u{1c}'
                | '\u{1d}'
                | '\u{1e}'
                | '\u{85}'
                | '\u{2028}'
                | '\u{2029}'
        );
        if boundary {
            out.push(&text[start..i]);
            let mut next = i + c.len_utf8();
            if c == '\r' {
                if let Some(&(j, '\n')) = chars.peek() {
                    chars.next();
                    next = j + 1;
                }
            }
            start = next;
        }
    }
    if start < text.len() {
        out.push(&text[start..]);
    }
    out
}

/// `^\s*#{1,6}\s+\S+` applied to an already-trimmed line.
fn is_heading(line: &str) -> bool {
    let hashes = line.bytes().take_while(|&b| b == b'#').count();
    if hashes == 0 || hashes > 6 {
        return false;
    }
    let mut rest = line[hashes..].chars();
    match rest.next() {
        Some(c) if c.is_whitespace() => {}
        _ => return false,
    }
    rest.skip_while(|c| c.is_whitespace()).next().is_some()
}

fn signature_of(text: &str) -> String {
    let mut out = String::new();
    for raw in py_splitlines(text) {
        let line = raw.trim();
        if line.is_empty() {
            continue;
        }
        if is_heading(line) {
            out.push('h');
        } else if line.starts_with('-') || line.starts_with('*') {
            out.push('b');
        } else {
            out.push('p');
        }
    }
    out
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

fn structural_report(req: &ReportRequest) -> Value {
    if req.outputs.is_empty() {
        // The tree returns ONLY these two keys for an empty mapping.
        return json!({"agents": 0, "converged": false});
    }
    let mut signatures: BTreeMap<String, String> = BTreeMap::new();
    let mut counts: BTreeMap<String, usize> = BTreeMap::new();
    for (name, text) in &req.outputs {
        let sig = signature_of(text);
        *counts.entry(sig.clone()).or_insert(0) += 1;
        signatures.insert(name.clone(), sig);
    }
    let top = counts.values().copied().max().unwrap_or(0);
    let share = round4(top as f64 / req.outputs.len() as f64);
    json!({
        "agents": req.outputs.len(),
        "signatures": signatures,
        "share": share,
        "converged": share >= req.threshold,
    })
}

// ---------- exports ----------

/// # Safety: `ptr` valid for `len` bytes.
#[no_mangle]
pub unsafe extern "C" fn pf_graph_analyse(ptr: *const u8, len: usize) -> PfBuf {
    guard(|| {
        let text = match decode(unsafe { borrow(ptr, len) }) {
            Ok(t) => t,
            Err(_) => return envelope_err("ML_PARSE", "graph request not utf-8"),
        };
        let req: AnalyseRequest = match serde_json::from_str(text) {
            Ok(r) => r,
            Err(e) => return envelope_err("ML_PARSE", &e.to_string()),
        };
        envelope_ok(&swarm_analyse(&req))
    })
}

/// # Safety: `ptr` valid for `len` bytes.
#[no_mangle]
pub unsafe extern "C" fn pf_graph_signature(ptr: *const u8, len: usize) -> PfBuf {
    guard(|| {
        let text = match decode(unsafe { borrow(ptr, len) }) {
            Ok(t) => t,
            Err(_) => return envelope_err("ML_PARSE", "signature request not utf-8"),
        };
        let req: SignatureRequest = match serde_json::from_str(text) {
            Ok(r) => r,
            Err(e) => return envelope_err("ML_PARSE", &e.to_string()),
        };
        envelope_ok(&json!(signature_of(&req.text)))
    })
}

/// # Safety: `ptr` valid for `len` bytes.
#[no_mangle]
pub unsafe extern "C" fn pf_graph_report(ptr: *const u8, len: usize) -> PfBuf {
    guard(|| {
        let text = match decode(unsafe { borrow(ptr, len) }) {
            Ok(t) => t,
            Err(_) => return envelope_err("ML_PARSE", "report request not utf-8"),
        };
        let req: ReportRequest = match serde_json::from_str(text) {
            Ok(r) => r,
            Err(e) => return envelope_err("ML_PARSE", &e.to_string()),
        };
        envelope_ok(&structural_report(&req))
    })
}

#[no_mangle]
pub extern "C" fn peerforge_abi_version_graph() -> u32 {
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

    fn analyse_json(v: Value) -> Value {
        swarm_analyse(&serde_json::from_value::<AnalyseRequest>(v).unwrap())
    }

    fn report_json(v: Value) -> Value {
        structural_report(&serde_json::from_value::<ReportRequest>(v).unwrap())
    }

    #[test]
    fn analyse_counts_only_declared_endpoints() {
        let v = analyse_json(json!({
            "nodes": ["b", "a", "a"],
            "edges": [{"from": "a", "to": "b"}, {"from": "a", "to": "ghost"}],
        }));
        assert_eq!(v["nodes"], json!(2));
        assert_eq!(v["edges"], json!(2));
        assert_eq!(v["fan_out"], json!({"a": 2, "b": 0}));
        assert_eq!(v["fan_in"], json!({"a": 0, "b": 1}));
        assert_eq!(v["isolated"], json!([]));
    }

    #[test]
    fn analyse_isolated_requires_both_counts_zero() {
        let v = analyse_json(json!({
            "nodes": ["a", "b", "c"],
            "edges": [{"from": "a", "to": "b"}],
        }));
        assert_eq!(v["isolated"], json!(["c"]));
    }

    #[test]
    fn analyse_empty_graph_is_a_report() {
        let v = analyse_json(json!({"nodes": [], "edges": []}));
        assert_eq!(v["nodes"], json!(0));
        assert_eq!(v["edges"], json!(0));
        assert_eq!(v["isolated"], json!([]));
    }

    #[test]
    fn signature_marks_heading_bullet_paragraph() {
        assert_eq!(signature_of("# H\n- x\ntext\n"), "hbp");
        assert_eq!(signature_of("####### not a heading"), "p");
        assert_eq!(signature_of("###nope"), "p");
        assert_eq!(signature_of("  * bullet"), "b");
        assert_eq!(signature_of(""), "");
    }

    #[test]
    fn report_empty_is_only_agents_and_converged() {
        assert_eq!(
            report_json(json!({"outputs": {}})),
            json!({"agents": 0, "converged": false})
        );
    }

    #[test]
    fn report_share_and_threshold() {
        let v = report_json(json!({
            "outputs": {"a": "# H", "b": "# H", "c": "text"},
            "threshold": 0.7,
        }));
        assert_eq!(v["agents"], json!(3));
        assert_eq!(v["share"], json!(0.6667));
        assert_eq!(v["converged"], json!(false));
    }

    #[test]
    fn report_rounds_before_comparing() {
        // 6/7 = 0.857142... -> round4 = 0.8571 -> converged at threshold 0.8571
        let v = report_json(json!({
            "outputs": {"a": "# H", "b": "# H", "c": "# H", "d": "# H",
                        "e": "# H", "f": "# H", "g": "text"},
            "threshold": 0.8571,
        }));
        assert_eq!(v["share"], json!(0.8571));
        assert_eq!(v["converged"], json!(true));
    }
}
