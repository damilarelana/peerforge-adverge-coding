// native/rust/bin/pf-cli/src/main.rs
//! PeerForge Adverge client. Static binary, no TLS (loopback only), no Python.
//! Satisfies Part 131's "TTFT <50ms (Rust CLI)" target without replacing the Python CLI.
use std::io::{BufRead, BufReader, Read, Write};
use std::net::{SocketAddr, TcpStream, ToSocketAddrs};
use std::process::ExitCode;
use std::time::Duration;

const DEFAULT_HOST: &str = "127.0.0.1";
const DEFAULT_PORT: u16 = 8765;
const DEFAULT_PREFIX: &str = "/api/v3";

struct Config {
    host: String,
    port: u16,
    prefix: String,
}

fn main() -> ExitCode {
    let argv: Vec<String> = std::env::args().skip(1).collect();
    if argv.is_empty() {
        usage();
        return ExitCode::from(2);
    }
    let (cfg, rest) = match parse_args(&argv) {
        Ok(v) => v,
        Err(e) => {
            eprintln!("error: {e}");
            return ExitCode::from(2);
        }
    };
    if rest.is_empty() {
        usage();
        return ExitCode::from(2);
    }
    let key = std::env::var("ADVERGE_API_KEY").unwrap_or_default();
    match rest[0].as_str() {
        // The transport verb: one GET of any path the service already exposes,
        // so a host can answer the CLI's reads without a second HTTP client.
        "get" => {
            if rest.len() < 2 {
                usage();
            }
            one_get(&cfg, &rest[1], &key)
        }
        "version" => {
            println!("pf-cli {}", env!("CARGO_PKG_VERSION"));
            ExitCode::SUCCESS
        }
        "run" => {
            if rest.len() < 2 {
                usage();
                return ExitCode::from(2);
            }
            let body = match read_description(&rest[1]) {
                Ok(text) => text,
                Err(e) => {
                    eprintln!("error: {e}");
                    return ExitCode::from(2);
                }
            };
            let mode = flag(&rest, "--mode").unwrap_or_else(|| "swarm_convergence".to_string());
            let payload = format!(
                r#"{{"task_description":{},"session_config":{{"mode":{}}}}}"#,
                json_str(&body),
                json_str(&mode)
            );
            respond(&cfg, "POST", &format!("{}/run", cfg.prefix), Some(&payload), &key, |v| {
                println!("Task queued: {}", v["task_id"].as_str().unwrap_or("<no task_id>"));
            })
        }
        "status" => {
            if rest.len() < 2 {
                usage();
                return ExitCode::from(2);
            }
            one_get(&cfg, &format!("{}/status/{}", cfg.prefix, encode_segment(&rest[1])), &key)
        }
        "stop" => {
            if rest.len() < 2 {
                usage();
                return ExitCode::from(2);
            }
            respond(
                &cfg,
                "POST",
                &format!("{}/stop/{}", cfg.prefix, encode_segment(&rest[1])),
                Some("{}"),
                &key,
                print_json,
            )
        }
        "list" | "runs" => one_get(&cfg, &format!("{}/tasks", cfg.prefix), &key),
        "info" => one_get(&cfg, &format!("{}/info", cfg.prefix), &key),
        "health" => one_get(&cfg, &format!("{}/health", cfg.prefix), &key),
        "capabilities" => one_get(&cfg, &format!("{}/capabilities", cfg.prefix), &key),
        other => {
            eprintln!("error: unknown command '{other}'");
            usage();
            ExitCode::from(2)
        }
    }
}

/// Remove `--host`/`--port` (and their values) from the argument vector before
/// dispatch, then resolve the base from `ADVERGE_API_BASE` or the defaults.
fn parse_args(argv: &[String]) -> Result<(Config, Vec<String>), String> {
    let (mut host, mut port, mut prefix) = parse_base(std::env::var("ADVERGE_API_BASE").ok().as_deref())?;
    let mut rest = Vec::with_capacity(argv.len());
    let mut i = 0;
    while i < argv.len() {
        let arg = &argv[i];
        if arg == "--host" {
            host = argv.get(i + 1).ok_or("--host needs a value")?.clone();
            i += 2;
        } else if let Some(value) = arg.strip_prefix("--host=") {
            host = value.to_string();
            i += 1;
        } else if arg == "--port" {
            port = argv
                .get(i + 1)
                .ok_or("--port needs a value")?
                .parse()
                .map_err(|_| "--port must be a number")?;
            i += 2;
        } else if let Some(value) = arg.strip_prefix("--port=") {
            port = value.parse().map_err(|_| "--port must be a number")?;
            i += 1;
        } else {
            rest.push(arg.clone());
            i += 1;
        }
    }
    Ok((Config { host, port, prefix }, rest))
}

fn parse_base(raw: Option<&str>) -> Result<(String, u16, String), String> {
    let Some(raw) = raw else {
        return Ok((DEFAULT_HOST.into(), DEFAULT_PORT, DEFAULT_PREFIX.into()));
    };
    let rest = raw
        .strip_prefix("http://")
        .ok_or("ADVERGE_API_BASE must be http:// (this client has no TLS)")?;
    let (authority, prefix) = match rest.find('/') {
        Some(i) => (&rest[..i], rest[i..].trim_end_matches('/').to_string()),
        None => (rest, DEFAULT_PREFIX.to_string()),
    };
    let (host, port) = match authority.rsplit_once(':') {
        Some((h, p)) => (
            h.to_string(),
            p.parse().map_err(|_| "bad port in ADVERGE_API_BASE")?,
        ),
        None => (authority.to_string(), DEFAULT_PORT),
    };
    Ok((host, port, prefix))
}

fn read_description(arg: &str) -> Result<String, String> {
    match std::fs::metadata(arg) {
        Ok(meta) if meta.is_file() => {
            std::fs::read_to_string(arg).map_err(|e| format!("cannot read {arg}: {e}"))
        }
        _ => Ok(arg.to_string()),
    }
}

fn one_get(cfg: &Config, path: &str, key: &str) -> ExitCode {
    respond(cfg, "GET", path, None, key, print_json)
}

fn flag(args: &[String], name: &str) -> Option<String> {
    args.iter().position(|a| a == name).and_then(|i| args.get(i + 1)).cloned()
}

/// RFC 3986 unreserved characters pass through; everything else is percent-encoded.
fn encode_segment(value: &str) -> String {
    let mut out = String::with_capacity(value.len());
    for byte in value.bytes() {
        match byte {
            b'A'..=b'Z' | b'a'..=b'z' | b'0'..=b'9' | b'-' | b'_' | b'.' | b'~' => {
                out.push(byte as char)
            }
            _ => out.push_str(&format!("%{byte:02X}")),
        }
    }
    out
}

fn print_json(v: &serde_json::Value) {
    println!("{}", serde_json::to_string_pretty(v).unwrap_or_else(|_| "{}".into()));
}

fn json_str(s: &str) -> String {
    serde_json::to_string(s).unwrap_or_else(|_| "\"\"".into())
}

/// Resolve every address for `host:port` and refuse the connection unless all of
/// them are loopback. `localhost` may resolve to both 127.0.0.1 and ::1; both pass.
fn connect(cfg: &Config) -> Result<TcpStream, String> {
    let addrs: Vec<SocketAddr> = (cfg.host.as_str(), cfg.port)
        .to_socket_addrs()
        .map_err(|e| format!("cannot resolve {}:{}: {e}", cfg.host, cfg.port))?
        .collect();
    if addrs.is_empty() {
        return Err(format!("no address for {}:{}", cfg.host, cfg.port));
    }
    if let Some(remote) = addrs.iter().find(|a| !a.ip().is_loopback()) {
        return Err(format!(
            "refusing non-loopback host {remote}: pf-cli sends the API key in clear text"
        ));
    }
    let mut last = String::new();
    for addr in addrs {
        match TcpStream::connect_timeout(&addr, Duration::from_secs(5)) {
            Ok(stream) => return Ok(stream),
            Err(e) => last = e.to_string(),
        }
    }
    Err(last)
}

/// Minimal HTTP/1.1 over a loopback TCP socket. Loopback only, so no TLS is required
/// and the binary needs no OpenSSL, no rustls, and no build-time network fetch.
fn respond<F: FnOnce(&serde_json::Value)>(
    cfg: &Config,
    method: &str,
    path: &str,
    body: Option<&str>,
    key: &str,
    on_ok: F,
) -> ExitCode {
    let mut stream = match connect(cfg) {
        Ok(s) => s,
        Err(e) => {
            eprintln!("ERROR: PeerForge service not running on {}:{} ({e}) (DIS-19)", cfg.host, cfg.port);
            return ExitCode::from(1);
        }
    };
    let len = body.map(|b| b.len()).unwrap_or(0);
    // The service is mounted under `cfg.prefix` (`/api/v3` by default). Without
    // this a caller's `get /health` reaches the root and 404s, and `get health`
    // sends a request line with no target at all -- uvicorn answers 400.
    let mut target = path.trim().to_string();
    if !target.starts_with('/') {
        target.insert(0, '/');
    }
    if !target.starts_with(cfg.prefix.as_str()) {
        target = format!("{}{}", cfg.prefix, target);
    }
    let mut req = format!(
        "{method} {target} HTTP/1.1\r\nHost: {}:{}\r\nAccept: application/json\r\nConnection: close\r\n",
        cfg.host, cfg.port
    );
    if !key.is_empty() {
        req.push_str(&format!("Authorization: Bearer {key}\r\n"));
    }
    if let Some(b) = body {
        req.push_str("Content-Type: application/json\r\n");
        req.push_str(&format!("Content-Length: {len}\r\n\r\n{b}"));
    } else {
        req.push_str("\r\n");
    }
    if stream.write_all(req.as_bytes()).is_err() {
        eprintln!("ERROR: write failed");
        return ExitCode::from(1);
    }
    let mut raw = String::new();
    if BufReader::new(&stream).read_to_string(&mut raw).is_err() {
        eprintln!("ERROR: read failed");
        return ExitCode::from(1);
    }
    let (status, payload) = match raw.split_once("\r\n\r\n") {
        Some((head, body)) => (head.lines().next().unwrap_or("").to_string(), body.to_string()),
        None => (raw.clone(), String::new()),
    };
    let code: u16 = status
        .split_whitespace()
        .nth(1)
        .and_then(|c| c.parse().ok())
        .unwrap_or(0);
    match code {
        200..=299 => match serde_json::from_str::<serde_json::Value>(&payload) {
            Ok(v) => {
                on_ok(&v);
                ExitCode::SUCCESS
            }
            Err(_) => {
                print!("{payload}");
                ExitCode::SUCCESS
            }
        },
        401 => {
            eprintln!("ERROR: 401 unauthorized (set ADVERGE_API_KEY)");
            ExitCode::from(1)
        }
        _ => {
            eprintln!("ERROR: HTTP {code}: {}", payload.trim());
            ExitCode::from(1)
        }
    }
}

fn usage() {
    eprintln!(
        "pf-cli {} — PeerForge Adverge client\n\n\
        Usage:\n  pf-cli run <file|text> [--mode MODE]\n  pf-cli status <task_id>\n  pf-cli stop <task_id>\n\
        \x20 pf-cli list | runs | info | health | capabilities | version\n\n\
        Options:\n  --host <h>   default 127.0.0.1 (loopback only)\n  --port <n>   default 8765\n\n\
        Env: ADVERGE_API_BASE (default http://localhost:8765/api/v3)\n\
        \x20    ADVERGE_API_KEY (required by the service; Part 13 fails closed)",
        env!("CARGO_PKG_VERSION")
    );
}

#[cfg(test)]
mod tests {
    use super::*;

    fn args(list: &[&str]) -> Vec<String> {
        list.iter().map(|s| s.to_string()).collect()
    }

    #[test]
    fn global_flags_are_stripped_before_dispatch() {
        let (cfg, rest) = parse_args(&args(&["--host", "127.0.0.1", "status", "abc"])).unwrap();
        assert_eq!(cfg.host, "127.0.0.1");
        assert_eq!(rest, args(&["status", "abc"]));
    }

    #[test]
    fn equals_form_and_port_are_accepted() {
        let (cfg, rest) = parse_args(&args(&["--host=127.0.0.1", "--port=9000", "list"])).unwrap();
        assert_eq!(cfg.port, 9000);
        assert_eq!(rest, args(&["list"]));
    }

    #[test]
    fn missing_flag_value_is_an_error() {
        assert!(parse_args(&args(&["run", "x", "--port"])).is_err());
        assert!(parse_args(&args(&["run", "x", "--port", "nope"])).is_err());
    }

    #[test]
    fn base_parsing_honours_path_and_rejects_tls() {
        let (host, port, prefix) = parse_base(Some("http://127.0.0.1:9001/custom/api")).unwrap();
        assert_eq!((host.as_str(), port, prefix.as_str()), ("127.0.0.1", 9001, "/custom/api"));
        assert!(parse_base(Some("https://127.0.0.1:8765/api/v3")).is_err());
    }

    #[test]
    fn path_segments_are_percent_encoded() {
        assert_eq!(encode_segment("a b/c"), "a%20b%2Fc");
        assert_eq!(encode_segment("safe-._~"), "safe-._~");
    }

    #[test]
    fn existing_file_is_read_and_missing_path_stays_literal() {
        let dir = std::env::temp_dir();
        let file = dir.join("pf_cli_description.txt");
        std::fs::write(&file, "from file").unwrap();
        assert_eq!(read_description(file.to_str().unwrap()).unwrap(), "from file");
        assert_eq!(read_description("plain description").unwrap(), "plain description");
        let _ = std::fs::remove_file(file);
    }

    #[test]
    fn non_loopback_host_is_refused_before_connect() {
        let cfg = Config { host: "192.0.2.1".into(), port: 8765, prefix: DEFAULT_PREFIX.into() };
        let err = connect(&cfg).unwrap_err();
        assert!(err.contains("non-loopback"), "{err}");
    }
}
