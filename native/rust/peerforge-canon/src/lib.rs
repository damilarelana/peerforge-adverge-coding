// native/rust/peerforge-canon/src/lib.rs
//! Fence extraction + selection, mirroring adverge/core/canonicalize.py exactly.
//! Bare fences are returned as *candidates*; Python runs ast.parse on them (the authority).
#![forbid(unsafe_op_in_unsafe_fn)]

use peerforge_abi::{borrow, decode, envelope_err, envelope_ok, guard, PfBuf};
use serde::Serialize;

/// One fenced block: the info string (lowercased, trimmed) and the body.
#[derive(Serialize)]
struct Block { info: String, body: String }

#[derive(Serialize)]
struct ExtractOut {
    /// Blocks whose info string is python / py / python3 — concatenated in order.
    selected: Vec<String>,
    /// Blocks with an empty info string. Python decides which ones parse.
    bare_candidates: Vec<String>,
    /// Every block, in document order (diagnostics; never used for selection).
    blocks: Vec<Block>,
    /// True when a fence was opened and never closed (the Python version tolerates this).
    unterminated: bool,
}

/// Python `str.splitlines()`: `\n`, `\r`, `\r\n`, `\v`, `\f`, `\x1c`-`\x1e`,
/// `U+0085`, `U+2028`, `U+2029`. The scanner must not use `split('\n')`: that
/// keeps `\r`, adds a trailing empty line, and diverges on CRLF drafts.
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

/// Scan markdown for fenced blocks. Identical to the Python scanner:
/// a line starting with ``` toggles fence state; the first such line carries the info string.
fn scan(text: &str) -> ExtractOut {
    let mut blocks: Vec<Block> = Vec::new();
    let mut info: Option<String> = None;
    let mut body: Vec<&str> = Vec::new();
    for line in py_splitlines(text) {
        if line.starts_with("```") {
            match info.take() {
                None => { info = Some(line[3..].trim().to_ascii_lowercase()); body.clear(); }
                Some(i) => { blocks.push(Block { info: i, body: body.join("\n") }); body.clear(); }
            }
        } else if info.is_some() {
            body.push(line);
        }
    }
    let unterminated = info.is_some();
    if let Some(i) = info {
        blocks.push(Block { info: i, body: body.join("\n") });
    }
    let mut selected = Vec::new();
    let mut bare = Vec::new();
    for b in &blocks {
        match b.info.as_str() {
            "python" | "py" | "python3" => selected.push(b.body.clone()),
            "" => bare.push(b.body.clone()),
            _ => {}
        }
    }
    ExtractOut { selected, bare_candidates: bare, blocks, unterminated }
}

/// # Safety: `ptr` valid for `len` bytes.
#[no_mangle]
pub unsafe extern "C" fn canon_extract(ptr: *const u8, len: usize) -> PfBuf {
    guard(|| {
        let text = match decode(unsafe { borrow(ptr, len) }) { Ok(t) => t, Err(_) => return envelope_err("ML_PARSE", "draft not utf-8") };
        envelope_ok(&scan(text))
    })
}

#[no_mangle]
pub extern "C" fn peerforge_abi_version_canon() -> u32 { peerforge_abi::PF_ABI_VERSION }

/// # Safety: see peerforge_abi::free_buf.
#[no_mangle]
pub unsafe extern "C" fn peerforge_free_buf(buf: PfBuf) { drop(buf); }

#[cfg(test)]
mod tests {
    use super::*;

    fn run(t: &str) -> ExtractOut {
        let b = unsafe { canon_extract(t.as_ptr(), t.len()) };
        let v: serde_json::Value = serde_json::from_slice(&unsafe { std::slice::from_raw_parts(b.ptr, b.len) }).unwrap();
        drop(b);
        serde_json::from_value(v["data"].clone()).unwrap()
    }

    #[test]
    fn selects_python_fences_in_order() {
        let out = run("a\n```python\nx=1\n```\nb\n```py\ny=2\n```\nc\n");
        assert_eq!(out.selected, vec!["x=1".to_string(), "y=2".to_string()]);
        assert!(out.bare_candidates.is_empty());
    }

    #[test]
    fn bare_fences_are_candidates_not_selections() {
        let out = run("```\nz=3\n```\n");
        assert!(out.selected.is_empty());
        assert_eq!(out.bare_candidates, vec!["z=3".to_string()]);
    }

    #[test]
    fn unterminated_fence_is_tolerated_and_reported() {
        let out = run("```python\nx=1\n");
        assert_eq!(out.selected, vec!["x=1".to_string()]);
        assert!(out.unterminated);
    }

    #[test]
    fn non_python_fences_are_ignored() {
        let out = run("```rust\nfn main(){}\n```\n");
        assert!(out.selected.is_empty());
        assert!(out.bare_candidates.is_empty());
        assert_eq!(out.blocks.len(), 1);
    }
}
