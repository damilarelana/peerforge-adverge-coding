// native/rust/peerforge-stream/src/lib.rs
//! The event-log tailer, as a library.
//!
//! This crate began as an SSE *server*: it bound a loopback port and spoke browser
//! SSE with `id:` sequencing and `Last-Event-ID` resume. This product cannot consume
//! that — `gui/frontend/shell/pf-shell.js` streams with `fetch()` precisely because
//! `EventSource` cannot carry `Authorization: Bearer` — and an unauthenticated
//! sidecar port would expose task events to anything on the host.
//!
//! So the server half is gone and the half that was actually hot remains: reading a
//! growing JSONL file from a byte offset, splitting complete lines, and parsing them.
//! Python keeps the frame format and stays the auth boundary, which is what makes
//! the wire bytes identical.
//!
//! `serde_json` is built with `preserve_order` in this workspace: without it a
//! round-trip reorders an object's keys and `json.dumps` would emit different bytes
//! for the same event.
#![forbid(unsafe_op_in_unsafe_fn)]

use peerforge_abi::{borrow, decode, envelope_err, envelope_ok, guard, PfBuf};
use serde::Serialize;

#[derive(Serialize)]
struct TailOut {
    /// Complete objects in file order. A half-written final line is not included.
    events: Vec<serde_json::Value>,
    /// Byte offset to hand back on the next call.
    next_offset: u64,
    /// True when the offset the caller held was past the end of the file, i.e. the
    /// log was rotated or truncated, and the read restarted at zero.
    restarted: bool,
}

#[derive(serde::Deserialize)]
struct TailReq {
    path: String,
    #[serde(default)]
    offset: u64,
    #[serde(default = "default_max")]
    max_events: usize,
}

fn default_max() -> usize {
    512
}

fn tail(req: &TailReq) -> TailOut {
    let Ok(bytes) = std::fs::read(&req.path) else {
        return TailOut { events: Vec::new(), next_offset: 0, restarted: false };
    };
    let mut offset = req.offset.min(bytes.len() as u64);
    let mut restarted = false;
    if req.offset > bytes.len() as u64 {
        // The file shrank under a held offset: start over rather than lose events.
        offset = 0;
        restarted = true;
    }
    let window = &bytes[offset as usize..];
    let Some(cut) = window.iter().rposition(|b| *b == b'\n') else {
        // No complete line yet: keep the offset and emit nothing.
        return TailOut { events: Vec::new(), next_offset: offset, restarted };
    };
    let mut events = Vec::new();
    let mut consumed = 0usize;
    for line in window[..cut].split(|b| *b == b'\n') {
        // Every segment in `window[..cut]` is followed by a newline; the last one's
        // newline is the `cut` itself.
        consumed += line.len() + 1;
        let Ok(text) = std::str::from_utf8(line) else { continue };
        let text = text.trim();
        if text.is_empty() {
            continue;
        }
        let Ok(value) = serde_json::from_str::<serde_json::Value>(text) else { continue };
        if value.is_object() {
            events.push(value);
            if events.len() >= req.max_events {
                break;
            }
        }
    }
    TailOut { events, next_offset: offset + consumed as u64, restarted }
}

/// # Safety: `ptr`/`len` must describe a readable buffer, as `peerforge_abi::borrow` documents.
#[no_mangle]
pub unsafe extern "C" fn pf_stream_tail(ptr: *const u8, len: usize) -> PfBuf {
    guard(|| {
        let raw = match decode(unsafe { borrow(ptr, len) }) {
            Ok(text) => text,
            Err(_) => return envelope_err("ML_PARSE", "request not utf-8"),
        };
        let req: TailReq = match serde_json::from_str(&raw) {
            Ok(value) => value,
            Err(error) => return envelope_err("ML_PARSE", &error.to_string()),
        };
        envelope_ok(&tail(&req))
    })
}

#[no_mangle]
pub extern "C" fn peerforge_abi_version_stream() -> u32 { peerforge_abi::PF_ABI_VERSION }

/// # Safety: see `peerforge_abi::free_buf`.
#[no_mangle]
pub unsafe extern "C" fn peerforge_free_buf(buf: PfBuf) { drop(buf) }

#[cfg(test)]
mod tests {
    use super::*;

    fn write(dir: &std::path::Path, name: &str, body: &str) -> String {
        let path = dir.join(name);
        std::fs::write(&path, body).unwrap();
        path.to_string_lossy().to_string()
    }

    #[test]
    fn a_half_written_line_is_not_emitted() {
        let dir = std::env::temp_dir().join("pf-stream-half");
        std::fs::create_dir_all(&dir).unwrap();
        let path = write(&dir, "a.jsonl", "{\"a\":1}\n{\"b\":2");
        let out = tail(&TailReq { path, offset: 0, max_events: 10 });
        assert_eq!(out.events.len(), 1);
        assert_eq!(out.next_offset, 8);
    }

    #[test]
    fn a_shrunk_file_restarts_instead_of_losing_events() {
        let dir = std::env::temp_dir().join("pf-stream-shrink");
        std::fs::create_dir_all(&dir).unwrap();
        let path = write(&dir, "b.jsonl", "{\"c\":3}\n");
        let out = tail(&TailReq { path, offset: 4096, max_events: 10 });
        assert!(out.restarted);
        assert_eq!(out.events.len(), 1);
        assert_eq!(out.next_offset, 8);
    }

    #[test]
    fn nothing_new_reads_to_an_empty_batch() {
        let dir = std::env::temp_dir().join("pf-stream-empty");
        std::fs::create_dir_all(&dir).unwrap();
        let path = write(&dir, "c.jsonl", "{\"d\":4}\n");
        let first = tail(&TailReq { path: path.clone(), offset: 0, max_events: 10 });
        let second = tail(&TailReq { path, offset: first.next_offset, max_events: 10 });
        assert!(second.events.is_empty());
        assert_eq!(second.next_offset, first.next_offset);
    }

    #[test]
    fn the_batch_bound_is_honoured_and_resumable() {
        let dir = std::env::temp_dir().join("pf-stream-bound");
        std::fs::create_dir_all(&dir).unwrap();
        let path = write(&dir, "d.jsonl", "{\"e\":5}\n{\"f\":6}\n{\"g\":7}\n");
        let first = tail(&TailReq { path: path.clone(), offset: 0, max_events: 2 });
        assert_eq!(first.events.len(), 2);
        let second = tail(&TailReq { path, offset: first.next_offset, max_events: 2 });
        assert_eq!(second.events.len(), 1);
    }
}
