// native/rust/peerforge-spawn/src/lib.rs
//! Part 9.0 SPC-1 / PGK-2 / PGK-3 process-group lifecycle.
//! SPEC-FORWARD: no v9.10 tree module forks a subprocess (`agent_spawner.spawn_agent`
//! is HTTP/offline in-process). Tests validate the Part 9.0 design, not tree parity.
#![forbid(unsafe_op_in_unsafe_fn)]

use nix::poll::{poll, PollFd, PollFlags, PollTimeout};
use nix::sys::signal::{kill, killpg, Signal};
use nix::sys::wait::{waitpid, WaitPidFlag, WaitStatus};
use nix::unistd::Pid;
use peerforge_abi::{borrow, decode, envelope_err, envelope_ok, guard, PfBuf};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::ffi::{CString, OsStr};
use std::os::fd::{AsFd, AsRawFd, FromRawFd, OwnedFd, RawFd};
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::PermissionsExt;
use std::time::{Duration, Instant};

#[derive(Deserialize)]
struct Req {
    argv: Vec<String>,
    #[serde(default)]
    cwd: Option<String>,
    #[serde(default)]
    env: Option<Vec<(String, String)>>,
    #[serde(default = "default_timeout_ms")]
    timeout_ms: u64,
    #[serde(default = "default_attempts")]
    attempts: u32,
}

fn default_timeout_ms() -> u64 {
    120_000
}

/// SPC-1: the first try plus one retry.
fn default_attempts() -> u32 {
    2
}

#[derive(Serialize)]
struct Out {
    exit_code: i32,
    stdout: String,
    stderr: String,
    duration_ms: u64,
    timeout: bool,
    stage: &'static str, // "ok" | "spawn_error" | "timeout"
    attempts: u32,
}

// ---------- preparation (all allocation happens before fork) ----------

fn resolve_exe(argv0: &str) -> Option<CString> {
    if argv0.contains('/') {
        return CString::new(argv0).ok();
    }
    let path = std::env::var_os("PATH")?;
    for dir in path.as_os_str().as_bytes().split(|b| *b == b':') {
        let mut candidate = Vec::with_capacity(dir.len() + 1 + argv0.len());
        candidate.extend_from_slice(dir);
        if !candidate.is_empty() && !candidate.ends_with(b"/") {
            candidate.push(b'/');
        }
        candidate.extend_from_slice(argv0.as_bytes());
        let os = OsStr::from_bytes(&candidate);
        if let Ok(meta) = std::fs::metadata(os) {
            if meta.is_file() && meta.permissions().mode() & 0o111 != 0 {
                return CString::new(candidate).ok();
            }
        }
    }
    None
}

/// Inherit the parent environment and apply `env` as overrides, matching the
/// `set_var` semantics of the old draft without calling `set_var` after `fork`.
fn build_env(overrides: Option<&[(String, String)]>) -> Result<Vec<CString>, String> {
    let mut map: BTreeMap<Vec<u8>, Vec<u8>> = std::env::vars_os()
        .map(|(k, v)| (k.as_bytes().to_vec(), v.as_bytes().to_vec()))
        .collect();
    if let Some(pairs) = overrides {
        for (k, v) in pairs {
            map.insert(k.as_bytes().to_vec(), v.as_bytes().to_vec());
        }
    }
    map.into_iter()
        .map(|(k, v)| {
            let mut entry = k;
            entry.push(b'=');
            entry.extend_from_slice(&v);
            CString::new(entry).map_err(|_| "env contains NUL".to_string())
        })
        .collect()
}

struct Prepared {
    exe: CString,
    argv: Vec<CString>,
    envp: Vec<CString>,
    cwd: Option<CString>,
    /// NULL-terminated pointer arrays, built before `fork` so the child never allocates.
    argv_ptrs: Vec<*const libc::c_char>,
    env_ptrs: Vec<*const libc::c_char>,
}

fn prepare(req: &Req) -> Result<Prepared, String> {
    if req.argv.is_empty() {
        return Err("empty argv".into());
    }
    let exe = resolve_exe(&req.argv[0])
        .ok_or_else(|| format!("executable not found: {}", req.argv[0]))?;
    let argv: Vec<CString> = req
        .argv
        .iter()
        .map(|s| CString::new(s.as_str()).map_err(|_| "argv contains NUL".to_string()))
        .collect::<Result<_, _>>()?;
    let envp = build_env(req.env.as_deref())?;
    let cwd = match &req.cwd {
        Some(dir) => Some(CString::new(dir.as_str()).map_err(|_| "cwd contains NUL".to_string())?),
        None => None,
    };
    let mut argv_ptrs: Vec<*const libc::c_char> = argv.iter().map(|c| c.as_ptr()).collect();
    argv_ptrs.push(std::ptr::null());
    let mut env_ptrs: Vec<*const libc::c_char> = envp.iter().map(|c| c.as_ptr()).collect();
    env_ptrs.push(std::ptr::null());
    Ok(Prepared { exe, argv, envp, cwd, argv_ptrs, env_ptrs })
}

// ---------- pidfd ----------

fn pidfd_open(pid: Pid) -> Option<RawFd> {
    let fd = unsafe { libc::syscall(libc::SYS_pidfd_open, pid.as_raw(), 0u32) };
    if fd < 0 {
        None
    } else {
        Some(fd as RawFd)
    }
}

/// Signal a process referenced by a pidfd: immune to PID reuse.
fn pidfd_signal(fd: RawFd, sig: Signal) -> bool {
    let rc = unsafe {
        libc::syscall(
            libc::SYS_pidfd_send_signal,
            fd,
            sig as i32,
            std::ptr::null::<libc::siginfo_t>(),
            0u32,
        )
    };
    rc == 0
}

fn is_group_leader(pid: Pid) -> bool {
    matches!(nix::unistd::getpgid(Some(pid)), Ok(pgid) if pgid == pid)
}

// ---------- pipes ----------

fn make_pipe() -> Result<(OwnedFd, OwnedFd), String> {
    let mut fds = [0i32; 2];
    // O_CLOEXEC: a failed exec cannot leak the descriptors into an unrelated program.
    // dup2() clears CLOEXEC on the duplicated stdout/stderr descriptors.
    if unsafe { libc::pipe2(fds.as_mut_ptr(), libc::O_CLOEXEC) } != 0 {
        return Err(format!("pipe2: {}", std::io::Error::last_os_error()));
    }
    Ok(unsafe { (OwnedFd::from_raw_fd(fds[0]), OwnedFd::from_raw_fd(fds[1])) })
}

/// Non-blocking drain; returns when the pipe is empty or closed.
fn drain(fd: &OwnedFd, sink: &mut Vec<u8>, chunk: &mut [u8]) {
    loop {
        match nix::unistd::read(fd.as_raw_fd(), chunk) {
            Ok(0) => break,
            Ok(n) => sink.extend_from_slice(&chunk[..n]),
            Err(nix::errno::Errno::EINTR) => continue,
            Err(_) => break,
        }
    }
}

// ---------- one attempt ----------

fn one_attempt(req: &Req, prepared: &Prepared) -> Out {
    let started = Instant::now();

    let (out_r, out_w) = match make_pipe() {
        Ok(p) => p,
        Err(reason) => return spawn_failure(reason),
    };
    let (err_r, err_w) = match make_pipe() {
        Ok(p) => p,
        Err(reason) => return spawn_failure(reason),
    };

    // Everything below `fork` is async-signal-safe. All pointers were built in
    // `prepare()`; the child performs no allocation and takes no locks.
    let child = match unsafe { libc::fork() } {
        -1 => return spawn_failure(format!("fork: {}", std::io::Error::last_os_error())),
        0 => {
            if unsafe { libc::setsid() } < 0 {
                unsafe { libc::_exit(127) };
            }
            if let Some(dir) = &prepared.cwd {
                if unsafe { libc::chdir(dir.as_ptr()) } != 0 {
                    unsafe { libc::_exit(127) };
                }
            }
            if unsafe { libc::dup2(out_w.as_raw_fd(), libc::STDOUT_FILENO) } < 0
                || unsafe { libc::dup2(err_w.as_raw_fd(), libc::STDERR_FILENO) } < 0
            {
                unsafe { libc::_exit(127) };
            }
            unsafe {
                libc::execve(
                    prepared.exe.as_ptr(),
                    prepared.argv_ptrs.as_ptr(),
                    prepared.env_ptrs.as_ptr(),
                )
            };
            unsafe { libc::_exit(127) };
        }
        pid => Pid::from_raw(pid),
    };

    // The parent must drop both write ends or the pipes never report EOF.
    drop(out_w);
    drop(err_w);

    let pidfd = pidfd_open(child);
    let deadline = Instant::now() + Duration::from_millis(req.timeout_ms);
    let mut out: Vec<u8> = Vec::new();
    let mut err: Vec<u8> = Vec::new();
    let mut chunk = [0u8; 65536];
    let mut status: Option<WaitStatus> = None;
    let mut timed_out = false;

    // Both read ends are non-blocking before the first drain. Without this the
    // `drain` below blocks in `read()` until the child writes or exits, so the
    // deadline is never re-checked: a 1000 ms limit on `sleep 5` returned after
    // 5026 ms claiming `timeout: true`. `poll` drives the reads instead.
    for fd in [&out_r, &err_r] {
        let raw = std::os::fd::AsRawFd::as_raw_fd(fd);
        let flags = unsafe { libc::fcntl(raw, libc::F_GETFL) };
        if flags >= 0 {
            unsafe { libc::fcntl(raw, libc::F_SETFL, flags | libc::O_NONBLOCK) };
        }
    }

    loop {
        let remaining = deadline.saturating_duration_since(Instant::now());
        if remaining.is_zero() {
            timed_out = true;
            break;
        }
        let ms = remaining.as_millis().min(200) as u16; // 200 ms cap keeps the reap check live
        let mut fds = [
            PollFd::new(out_r.as_fd(), PollFlags::POLLIN),
            PollFd::new(err_r.as_fd(), PollFlags::POLLIN),
        ];
        match poll(&mut fds, PollTimeout::from(ms)) {
            Ok(_) => {}
            Err(nix::errno::Errno::EINTR) => continue,
            // A poll failure is treated as a teardown condition rather than risking a hang.
            Err(_) => {
                timed_out = true;
                break;
            }
        }
        drain(&out_r, &mut out, &mut chunk);
        drain(&err_r, &mut err, &mut chunk);
        match waitpid(child, Some(WaitPidFlag::WNOHANG)) {
            Ok(WaitStatus::StillAlive) => {}
            Ok(st) => {
                status = Some(st);
                break;
            }
            Err(nix::errno::Errno::ECHILD) => break, // already reaped
            Err(_) => break,
        }
    }

    if timed_out {
        // SIGTERM the group, then the leader through the pidfd. The pidfd stays
        // open until after SIGKILL and the final reap, so no PID can be reused.
        if is_group_leader(child) {
            let _ = killpg(child, Signal::SIGTERM);
        }
        if let Some(fd) = pidfd {
            let _ = pidfd_signal(fd, Signal::SIGTERM);
        }

        // The child itself is signalled unconditionally. Two paths can leave it
        // alive otherwise: a child that never became a group leader (killpg is a
        // no-op) and a host where pidfd_open fails. Measured before this line: a
        // 1000 ms deadline on `sleep 5` returned after 5026 ms with
        // `timeout: true` — the verdict was right and the kill never happened,
        // which is why `kill` sat imported and unused in this file.
        let _ = kill(child, Signal::SIGKILL);

        let grace = Instant::now() + Duration::from_secs(3);
        while status.is_none() && Instant::now() < grace {
            match waitpid(child, Some(WaitPidFlag::WNOHANG)) {
                Ok(WaitStatus::StillAlive) => std::thread::sleep(Duration::from_millis(25)),
                Ok(st) => {
                    status = Some(st);
                    break;
                }
                Err(_) => break,
            }
            drain(&out_r, &mut out, &mut chunk);
            drain(&err_r, &mut err, &mut chunk);
        }

        if status.is_none() {
            if is_group_leader(child) {
                let _ = killpg(child, Signal::SIGKILL);
            }
            if let Some(fd) = pidfd {
                let _ = pidfd_signal(fd, Signal::SIGKILL);
            }
            if let Ok(st) = waitpid(child, None) {
                status = Some(st);
            }
        }

        // Capture whatever the killed group wrote before it died.
        drain(&out_r, &mut out, &mut chunk);
        drain(&err_r, &mut err, &mut chunk);
        if let Some(fd) = pidfd {
            let _ = unsafe { libc::close(fd) };
        }
        return Out {
            exit_code: 124,
            stdout: String::from_utf8_lossy(&out).into_owned(),
            stderr: if err.is_empty() {
                format!("timeout {}ms", req.timeout_ms)
            } else {
                String::from_utf8_lossy(&err).into_owned()
            },
            duration_ms: started.elapsed().as_millis() as u64,
            timeout: true,
            stage: "timeout",
            attempts: 1,
        };
    }

    // Reap exactly once. If the loop already stored a status, use it; the second
    // waitpid in the old draft returned ECHILD and reported -1.
    let status = match status {
        Some(st) => st,
        None => match waitpid(child, None) {
            Ok(st) => st,
            Err(_) => WaitStatus::StillAlive,
        },
    };
    if let Some(fd) = pidfd {
        let _ = unsafe { libc::close(fd) };
    }
    drain(&out_r, &mut out, &mut chunk);
    drain(&err_r, &mut err, &mut chunk);

    let code = match status {
        WaitStatus::Exited(_, c) => c,
        WaitStatus::Signaled(_, s, _) => 128 + s as i32,
        _ => -1,
    };
    Out {
        exit_code: code,
        stdout: String::from_utf8_lossy(&out).into_owned(),
        stderr: String::from_utf8_lossy(&err).into_owned(),
        duration_ms: started.elapsed().as_millis() as u64,
        timeout: false,
        stage: "ok",
        attempts: 1,
    }
}

fn spawn_failure(reason: String) -> Out {
    Out {
        exit_code: 127,
        stdout: String::new(),
        stderr: reason,
        duration_ms: 0,
        timeout: false,
        stage: "spawn_error",
        attempts: 1,
    }
}

impl Out {
    fn transient(&self) -> bool {
        self.exit_code == 75
            || ["429", "503", "504", "rate limit", "Rate limit"]
                .iter()
                .any(|needle| self.stderr.contains(needle))
    }
}

/// Python `time.sleep(2 ** attempt)`; zero in tests so the retry path is fast.
fn backoff(attempt: u32) -> Duration {
    if cfg!(test) {
        Duration::ZERO
    } else {
        Duration::from_secs(2u64.pow(attempt))
    }
}

/// # Safety: `ptr` valid for `len` bytes.
#[no_mangle]
pub unsafe extern "C" fn pf_spawn_run(ptr: *const u8, len: usize) -> PfBuf {
    guard(|| {
        let text = match decode(unsafe { borrow(ptr, len) }) {
            Ok(t) => t,
            Err(_) => return envelope_err("ML_PARSE", "request not utf-8"),
        };
        let req: Req = match serde_json::from_str(text) {
            Ok(r) => r,
            Err(e) => return envelope_err("ML_PARSE", &e.to_string()),
        };
        let prepared = match prepare(&req) {
            Ok(p) => p,
            Err(reason) => return envelope_ok(&spawn_failure(reason)),
        };
        let max_attempts = req.attempts.clamp(1, 2); // SPC-1: at most one retry
        let mut attempts = 1u32;
        let mut last = one_attempt(&req, &prepared);
        while attempts < max_attempts && last.transient() && !last.timeout {
            attempts += 1;
            std::thread::sleep(backoff(attempts));
            last = one_attempt(&req, &prepared);
        }
        last.attempts = attempts;
        envelope_ok(&last)
    })
}

#[no_mangle]
pub extern "C" fn peerforge_abi_version_spawn() -> u32 {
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

    fn run(req_json: &str) -> serde_json::Value {
        let b = unsafe { pf_spawn_run(req_json.as_ptr(), req_json.len()) };
        let v: serde_json::Value =
            serde_json::from_slice(unsafe { std::slice::from_raw_parts(b.ptr, b.len) }).unwrap();
        drop(b);
        v
    }

    #[test]
    fn captures_stdout_and_exit_zero() {
        let v = run(r#"{"argv":["/bin/sh","-c","echo hi; exit 0"],"timeout_ms":5000}"#);
        assert_eq!(v["data"]["exit_code"], serde_json::json!(0));
        assert_eq!(v["data"]["stdout"], serde_json::json!("hi\n"));
        assert_eq!(v["data"]["stage"], serde_json::json!("ok"));
        assert_eq!(v["data"]["attempts"], serde_json::json!(1));
    }

    #[test]
    fn captures_stderr_separately() {
        let v = run(r#"{"argv":["/bin/sh","-c","echo out; echo err 1>&2; exit 3"],"timeout_ms":5000}"#);
        assert_eq!(v["data"]["exit_code"], serde_json::json!(3));
        assert_eq!(v["data"]["stdout"], serde_json::json!("out\n"));
        assert_eq!(v["data"]["stderr"], serde_json::json!("err\n"));
    }

    #[test]
    fn timeout_reaps_the_group_and_returns_124() {
        let v = run(r#"{"argv":["/bin/sh","-c","sleep 30"],"timeout_ms":300}"#);
        assert_eq!(v["data"]["exit_code"], serde_json::json!(124));
        assert_eq!(v["data"]["timeout"], serde_json::json!(true));
        assert_eq!(v["data"]["stage"], serde_json::json!("timeout"));
    }

    #[test]
    fn empty_argv_is_127() {
        let v = run(r#"{"argv":[],"timeout_ms":1000}"#);
        assert_eq!(v["data"]["exit_code"], serde_json::json!(127));
        assert_eq!(v["data"]["stage"], serde_json::json!("spawn_error"));
    }

    #[test]
    fn missing_executable_is_127_without_forking() {
        let v = run(r#"{"argv":["/definitely/not/here"],"timeout_ms":1000}"#);
        assert_eq!(v["data"]["exit_code"], serde_json::json!(127));
        assert_eq!(v["data"]["stage"], serde_json::json!("spawn_error"));
    }

    #[test]
    fn signal_death_reports_128_plus_signal() {
        let v = run(r#"{"argv":["/bin/sh","-c","kill -TERM $$"],"timeout_ms":5000}"#);
        assert_eq!(v["data"]["exit_code"], serde_json::json!(143));
    }

    #[test]
    fn non_transient_failure_is_not_retried() {
        let v = run(r#"{"argv":["/bin/sh","-c","exit 3"],"timeout_ms":5000}"#);
        assert_eq!(v["data"]["attempts"], serde_json::json!(1));
    }

    #[test]
    fn transient_exit_75_is_retried_once() {
        let v = run(r#"{"argv":["/bin/sh","-c","exit 75"],"timeout_ms":5000}"#);
        assert_eq!(v["data"]["exit_code"], serde_json::json!(75));
        assert_eq!(v["data"]["attempts"], serde_json::json!(2));
    }

    #[test]
    fn cwd_and_env_overrides_apply() {
        let v = run(r#"{"argv":["/bin/sh","-c","pwd; echo $PF_TEST"],"cwd":"/tmp","env":[["PF_TEST","yes"]],"timeout_ms":5000}"#);
        assert_eq!(v["data"]["stdout"], serde_json::json!("/tmp\nyes\n"));
    }
}
