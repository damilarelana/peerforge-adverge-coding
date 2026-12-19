// native/rust/peerforge-abi/src/lib.rs
//! Shared ABI v1. Owns PfBuf, the JSON envelope, and the safe slice helper.
//! Part 365 §365.6.3. Adopts Part 122's packed-buffer idiom.
#![forbid(unsafe_op_in_unsafe_fn)]

pub const PF_ABI_VERSION: u32 = 1;

/// Options: `{"ptr","len","cap"}`. Ownership passes to the caller on return.
#[repr(C)]
pub struct PfBuf {
    pub ptr: *mut u8,
    pub len: usize,
    pub cap: usize,
}

impl PfBuf {
    /// Move a Vec's allocation into a PfBuf without copying.
    pub fn from_vec(mut v: Vec<u8>) -> Self {
        let buf = PfBuf { ptr: v.as_mut_ptr(), len: v.len(), cap: v.capacity() };
        std::mem::forget(v);
        buf
    }
    /// The sentinel returned when an allocation could not be described.
    /// It is always freed safely because `into_vec` checks the null pointer.
    pub fn empty() -> Self {
        PfBuf { ptr: std::ptr::null_mut(), len: 0, cap: 0 }
    }
    /// # Safety
    /// `self` must have come from `from_vec`, `empty`, or a successful FFI
    /// return, and must not have been freed before.
    pub unsafe fn into_vec(self) -> Vec<u8> {
        // ManuallyDrop is mandatory: `self` has a Drop impl, so without it the
        // reconstructed Vec and the drop glue would both free the same allocation.
        let this = std::mem::ManuallyDrop::new(self);
        if this.ptr.is_null() { Vec::new() }
        else { unsafe { Vec::from_raw_parts(this.ptr, this.len, this.cap) } }
    }
}

impl Drop for PfBuf {
    /// Only used for stack temporaries inside Rust; the ABI hands ownership to C/Python.
    fn drop(&mut self) {
        if !self.ptr.is_null() {
            // Reconstruct and drop exactly the allocation we were handed.
            let v = unsafe { Vec::from_raw_parts(self.ptr, self.len, self.cap) };
            self.ptr = std::ptr::null_mut();
            drop(v);
        }
    }
}

/// Serialise a success envelope. Serialisation cannot fail for the value types used here;
/// if it somehow does, a valid failure envelope is returned instead of an empty buffer (ABI-4).
pub fn envelope_ok<T: serde::Serialize>(data: &T) -> PfBuf {
    let value = serde_json::json!({ "ok": true, "data": data });
    match serde_json::to_vec(&value) {
        Ok(bytes) => PfBuf::from_vec(bytes),
        Err(_) => envelope_err("ML_INTERNAL", "envelope encode failed"),
    }
}

/// Serialise a failure envelope. A hand-written fallback guarantees non-empty output.
pub fn envelope_err(code: &str, reason: &str) -> PfBuf {
    let value = serde_json::json!({ "ok": false, "code": code, "reason": reason });
    match serde_json::to_vec(&value) {
        Ok(bytes) => PfBuf::from_vec(bytes),
        Err(_) => PfBuf::from_vec(
            b"{\"ok\":false,\"code\":\"ML_INTERNAL\",\"reason\":\"envelope encode failed\"}".to_vec(),
        ),
    }
}

/// Borrow an input slice. A null pointer or a zero length yields an empty slice.
///
/// # Safety
/// `ptr` must be valid for `len` readable bytes for the duration of the call.
pub unsafe fn borrow<'a>(ptr: *const u8, len: usize) -> &'a [u8] {
    if ptr.is_null() || len == 0 {
        &[]
    } else {
        unsafe { std::slice::from_raw_parts(ptr, len) }
    }
}

/// Decode a UTF-8 input slice, mapping every failure to ML_PARSE.
pub fn decode<'a>(bytes: &'a [u8]) -> Result<&'a str, (String, String)> {
    std::str::from_utf8(bytes).map_err(|e| ("ML_PARSE".to_string(), e.to_string()))
}

/// Run an exported body and convert any panic into ML_INTERNAL (ABI-6).
///
/// `AssertUnwindSafe` is used deliberately: the exported bodies hold no
/// cross-call invariant that a caught panic could corrupt, because every
/// resource they touch lives behind its own mutex and is re-validated on the
/// next call. A caught panic therefore degrades one call, never the process.
pub fn guard<F: FnOnce() -> PfBuf>(f: F) -> PfBuf {
    match std::panic::catch_unwind(std::panic::AssertUnwindSafe(f)) {
        Ok(buf) => buf,
        Err(_) => envelope_err("ML_INTERNAL", "panic caught at the FFI boundary"),
    }
}

#[no_mangle]
pub extern "C" fn peerforge_abi_version() -> u32 { PF_ABI_VERSION }

/// Rust-side helper for tests. The `#[no_mangle] peerforge_free_buf` C export is
/// defined by each cdylib, so the ABI rlib does not emit a second symbol.
///
/// # Safety
/// `buf` must have come from a PeerForge native function and not have been freed before.
pub unsafe fn free_buf(buf: PfBuf) {
    drop(buf); // Drop::drop reconstructs and frees the allocation exactly once.
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn version_is_one() { assert_eq!(peerforge_abi_version(), 1); }

    #[test]
    fn envelope_is_never_empty() {
        let e = envelope_err("ML_PARSE", "x");
        assert!(!e.is_null_len());
        let v: serde_json::Value = serde_json::from_slice(
            &unsafe { std::slice::from_raw_parts(e.ptr, e.len) }).unwrap();
        assert_eq!(v["ok"], serde_json::json!(false));
        drop(e);
    }

    #[test]
    fn guard_turns_panic_into_internal() {
        let b = guard(|| panic!("boom"));
        let v: serde_json::Value = serde_json::from_slice(
            &unsafe { std::slice::from_raw_parts(b.ptr, b.len) }).unwrap();
        assert_eq!(v["code"], "ML_INTERNAL");
        drop(b);
    }

    impl PfBuf { fn is_null_len(&self) -> bool { self.ptr.is_null() || self.len == 0 } }
}
