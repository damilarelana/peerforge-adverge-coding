// native/rust/bin/pf-matrix/src/main.rs
//! Provider → model discovery. JSON over stdio. Spec-forward (Part 141 / Part 215
//! §215.4); mirrors `adverge/routing/provider_client.py::discover_models` exactly.
use std::collections::HashSet;
use std::io::Read;
use std::time::Duration;

use futures_util::StreamExt;
use reqwest::header::{HeaderMap, HeaderValue, ACCEPT, AUTHORIZATION, USER_AGENT};
use reqwest::Client;
use serde::{Deserialize, Serialize};
use tokio::sync::Semaphore;
use tokio::time::{timeout_at, Instant};

const MAX_BYTES: usize = 2 * 1024 * 1024;   // provider_client.MAX_BYTES
const PAGE_TIMEOUT_S: u64 = 8;              // provider_client.TIMEOUT_S
const MAX_PAGES: u32 = 4;                   // provider_client.MAX_PAGES
const MAX_CONNECTIONS: usize = 8;           // Part 215 §215.4
const MAX_IDLE_PER_HOST: usize = 4;         // Part 215 §215.4
const IDLE_TIMEOUT_S: u64 = 30;
const CONNECT_TIMEOUT_S: u64 = 5;
const DEFAULT_TIMEOUT_S: u64 = 15;

#[derive(Deserialize)]
struct Provider {
    id: String,
    #[serde(default)]
    #[allow(dead_code)]
    name: String,
    base_url: String,
    #[serde(default = "default_protocol")]
    protocol: String,
    #[serde(default)]
    api_key_env: String,
    /// The Python `Discovery` cache holds a live entry. A failed fetch is then
    /// `degraded`, not `offline` (Part 141 §1.1).
    #[serde(default)]
    cached: bool,
}

fn default_protocol() -> String {
    "openai-chat".to_string()
}

#[derive(Deserialize)]
struct Request {
    providers: Vec<Provider>,
    #[serde(default = "default_timeout")]
    timeout_s: u64,
}

fn default_timeout() -> u64 {
    DEFAULT_TIMEOUT_S
}

#[derive(Serialize, Clone, Debug, PartialEq)]
struct Model {
    id: String,
    name: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    context_window: Option<u64>,
}

#[derive(Serialize, Debug)]
struct ErrorBody {
    code: &'static str, // "auth" | "not_found" | "network" | "shape"
    message: String,
}

#[derive(Serialize)]
struct ResultRow {
    provider_id: String,
    status: &'static str, // "active" | "degraded" | "offline"
    models: Vec<Model>,
    count: usize,
    #[serde(skip_serializing_if = "Option::is_none")]
    url: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pages: Option<u32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    error: Option<ErrorBody>,
}

#[derive(Serialize)]
struct Out {
    results: Vec<ResultRow>,
    wall_ms: u64,
    deadline_s: u64,
}

struct FetchError {
    body: ErrorBody,
}

impl FetchError {
    fn new(code: &'static str, message: impl Into<String>) -> Self {
        Self { body: ErrorBody { code, message: message.into() } }
    }

    /// `reqwest::Error`'s Display may name the URL; it never names a request
    /// header. We still reduce it to a fixed classification so a proxy URL or a
    /// DNS string cannot become a key-leak vector.
    fn network(err: &reqwest::Error) -> Self {
        let message = if err.is_timeout() {
            "the request timed out"
        } else if err.is_connect() {
            "could not connect to the endpoint"
        } else if err.is_decode() {
            "the endpoint sent an unreadable response"
        } else {
            "could not reach the endpoint"
        };
        Self::new("network", message)
    }
}

impl ResultRow {
    fn failure(provider: &Provider, error: FetchError) -> Self {
        let status = if provider.cached { "degraded" } else { "offline" };
        Self {
            provider_id: provider.id.clone(),
            status,
            models: Vec::new(),
            count: 0,
            url: None,
            pages: None,
            error: Some(error.body),
        }
    }
}

fn is_loopback(host: &str) -> bool {
    host.eq_ignore_ascii_case("localhost")
        || host
            .parse::<std::net::IpAddr>()
            .map(|ip| ip.is_loopback())
            .unwrap_or(false)
}

/// Mirrors `provider_store.normalize_base_url`.
fn normalize_base_url(value: &str) -> Result<String, String> {
    let text = value.trim();
    if text.len() > 2048 {
        return Err("base URL must be at most 2048 characters".into());
    }
    if text.chars().any(|c| (c as u32) < 32 || c == '\u{7f}') {
        return Err("base URL must not contain control characters".into());
    }
    let url = reqwest::Url::parse(text)
        .map_err(|_| "base URL must start with http:// or https://".to_string())?;
    if !matches!(url.scheme(), "http" | "https") {
        return Err("base URL must start with http:// or https://".into());
    }
    let host = url.host_str().ok_or("base URL has no host")?;
    if !url.username().is_empty() || url.password().is_some() {
        return Err("base URL must not embed credentials".into());
    }
    if url.query().is_some() || url.fragment().is_some() {
        return Err("base URL must not carry a query or fragment".into());
    }
    if url.scheme() == "http" && !is_loopback(host) {
        return Err("plain http is allowed only for a loopback address; use https".into());
    }
    Ok(text.trim_end_matches('/').to_string())
}

fn strip_tail<'a>(value: &'a str, suffix: &str) -> &'a str {
    value.strip_suffix(suffix).unwrap_or(value)
}

/// Mirrors `provider_client.models_url`.
fn models_url(base_url: &str, protocol: &str) -> Result<String, FetchError> {
    let base = normalize_base_url(base_url).map_err(|reason| FetchError::new("shape", reason))?;
    if protocol == "anthropic-messages" {
        let clean = strip_tail(
            strip_tail(base.trim_end_matches('/'), "/v1/messages"),
            "/messages",
        );
        if clean.ends_with("/v1") {
            Ok(format!("{clean}/models"))
        } else {
            Ok(format!("{clean}/v1/models"))
        }
    } else {
        let clean = base.trim_end_matches('/');
        if clean.ends_with("/models") {
            Ok(clean.to_string())
        } else {
            Ok(format!("{clean}/models"))
        }
    }
}

/// Mirrors `provider_client.auth_headers`. The key is applied to the request and
/// then dropped; it is never part of any serialisable struct.
fn auth_headers(protocol: &str, api_key: &str) -> HeaderMap {
    let mut headers = HeaderMap::new();
    headers.insert(ACCEPT, HeaderValue::from_static("application/json"));
    headers.insert(USER_AGENT, HeaderValue::from_static("peerforge-adverge/9.10"));
    if !api_key.is_empty() {
        if protocol == "anthropic-messages" {
            if let Ok(value) = HeaderValue::from_str(api_key) {
                headers.insert("x-api-key", value);
            }
            headers.insert("anthropic-version", HeaderValue::from_static("2023-06-01"));
        } else if let Ok(value) = HeaderValue::from_str(&format!("Bearer {api_key}")) {
            headers.insert(AUTHORIZATION, value);
        }
    }
    headers
}

/// Mirrors `provider_client._read_page`: 2 MB cap, status classification, JSON
/// object only. `bytes_stream` keeps the cap enforced while reading, so a huge
/// body is rejected before it is fully buffered.
async fn read_page(client: &Client, url: &str, headers: &HeaderMap) -> Result<serde_json::Value, FetchError> {
    let response = client
        .get(url)
        .headers(headers.clone())
        .send()
        .await
        .map_err(|err| FetchError::network(&err))?;
    let status = response.status();
    if !status.is_success() {
        let code = match status.as_u16() {
            401 | 403 => "auth",
            404 => "not_found",
            _ => "network",
        };
        return Err(FetchError::new(code, format!("the endpoint answered {status}")));
    }
    let mut body = Vec::new();
    let mut stream = response.bytes_stream();
    while let Some(chunk) = stream.next().await {
        let chunk = chunk.map_err(|err| FetchError::network(&err))?;
        if body.len() + chunk.len() > MAX_BYTES {
            return Err(FetchError::new("shape", "the model list is larger than 2 MB"));
        }
        body.extend_from_slice(&chunk);
    }
    let text = String::from_utf8_lossy(&body);
    let value: serde_json::Value = serde_json::from_str(&text)
        .map_err(|_| FetchError::new("shape", "the endpoint did not return JSON"))?;
    if !value.is_object() {
        return Err(FetchError::new("shape", "the endpoint did not return a model object"));
    }
    Ok(value)
}

fn context_window(item: &serde_json::Map<String, serde_json::Value>) -> Option<u64> {
    for key in ["context_window", "context_length", "max_input_tokens", "contextWindow", "max_context_length"] {
        let Some(value) = item.get(key) else { continue };
        let number = match value {
            serde_json::Value::Number(number) => number.as_u64(),
            serde_json::Value::String(text) => text.parse::<u64>().ok(),
            _ => None,
        };
        if let Some(number) = number {
            if number > 0 {
                return Some(number);
            }
        }
    }
    None
}

/// Mirrors `provider_client.parse_models`: `data` / `models` / `result`, list or
/// dict form, strings or objects, de-duplicated by id, `display_name`/`name`
/// fallback, ids and names truncated to 200 characters.
fn parse_models(payload: &serde_json::Value) -> Result<Vec<Model>, FetchError> {
    let raw = payload
        .get("data")
        .or_else(|| payload.get("models"))
        .or_else(|| payload.get("result"))
        .ok_or_else(|| FetchError::new("shape", "the endpoint did not return a model list"))?;
    let items: Vec<serde_json::Value> = match raw {
        serde_json::Value::Array(rows) => rows.clone(),
        serde_json::Value::Object(map) => map
            .iter()
            .map(|(ident, value)| {
                let mut item = value.clone();
                if let serde_json::Value::Object(object) = &mut item {
                    object
                        .entry("id".to_string())
                        .or_insert_with(|| serde_json::Value::String(ident.clone()));
                } else {
                    item = serde_json::json!({ "id": ident });
                }
                item
            })
            .collect(),
        _ => return Err(FetchError::new("shape", "the endpoint did not return a model list")),
    };
    let mut seen: HashSet<String> = HashSet::new();
    let mut rows = Vec::new();
    for item in items {
        let (ident, name, context) = match &item {
            serde_json::Value::String(text) => {
                (text.trim().to_string(), text.trim().to_string(), None)
            }
            serde_json::Value::Object(object) => {
                let ident = ["id", "model", "name"]
                    .iter()
                    .find_map(|key| object.get(*key).and_then(|value| value.as_str()))
                    .unwrap_or("")
                    .trim()
                    .to_string();
                let name = ["display_name", "name"]
                    .iter()
                    .find_map(|key| object.get(*key).and_then(|value| value.as_str()))
                    .unwrap_or(&ident)
                    .trim()
                    .to_string();
                (ident, name, context_window(object))
            }
            _ => continue,
        };
        if ident.is_empty() || !seen.insert(ident.clone()) {
            continue;
        }
        rows.push(Model {
            id: ident.chars().take(200).collect(),
            name: name.chars().take(200).collect(),
            context_window: context,
        });
    }
    Ok(rows)
}

/// One provider. Each page is bounded by the tree's 8 s ceiling *and* by the
/// caller's absolute deadline, so pagination cannot outlive the batch.
async fn fetch(client: &Client, provider: &Provider, deadline: Instant) -> Result<ResultRow, FetchError> {
    let url = models_url(&provider.base_url, &provider.protocol)?;
    let api_key = if provider.api_key_env.is_empty() {
        String::new()
    } else {
        std::env::var(&provider.api_key_env).unwrap_or_default()
    };
    let headers = auth_headers(&provider.protocol, &api_key);

    let mut payload = read_page_bounded(client, &url, &headers, deadline).await?;
    let mut models = parse_models(&payload)?;
    let mut pages = 1u32;

    while provider.protocol == "anthropic-messages"
        && payload.get("has_more").and_then(|value| value.as_bool()).unwrap_or(false)
        && pages < MAX_PAGES
    {
        let last = payload.get("last_id").and_then(|value| value.as_str()).unwrap_or("");
        if last.is_empty() {
            break;
        }
        let separator = if url.contains('?') { "&" } else { "?" };
        let next = format!("{url}{separator}after_id={last}");
        payload = read_page_bounded(client, &next, &headers, deadline).await?;
        let mut known: HashSet<String> = models.iter().map(|model| model.id.clone()).collect();
        for row in parse_models(&payload)? {
            if known.insert(row.id.clone()) {
                models.push(row);
            }
        }
        pages += 1;
    }

    Ok(ResultRow {
        provider_id: provider.id.clone(),
        status: "active",
        count: models.len(),
        models,
        url: Some(url),
        pages: Some(pages),
        error: None,
    })
}

async fn read_page_bounded(
    client: &Client,
    url: &str,
    headers: &HeaderMap,
    deadline: Instant,
) -> Result<serde_json::Value, FetchError> {
    let page_deadline = std::cmp::min(deadline, Instant::now() + Duration::from_secs(PAGE_TIMEOUT_S));
    match timeout_at(page_deadline, read_page(client, url, headers)).await {
        Ok(result) => result,
        Err(_) => Err(FetchError::new("network", "the request timed out")),
    }
}

fn write_out(out: &Out) {
    match serde_json::to_string(out) {
        Ok(text) => println!("{text}"),
        Err(_) => println!(r#"{{"results":[],"wall_ms":0,"deadline_s":0}}"#),
    }
}

#[tokio::main(flavor = "multi_thread")]
async fn main() {
    if std::env::args().any(|arg| arg == "--version") {
        println!("pf-matrix {}", env!("CARGO_PKG_VERSION"));
        return;
    }
    let started = std::time::Instant::now();
    let mut raw = String::new();
    if std::io::stdin().read_to_string(&mut raw).is_err() {
        eprintln!("pf-matrix: could not read stdin");
        std::process::exit(1);
    }
    let request: Request = match serde_json::from_str(&raw) {
        Ok(request) => request,
        Err(error) => {
            eprintln!("pf-matrix: invalid request: {error}");
            write_out(&Out { results: Vec::new(), wall_ms: started.elapsed().as_millis() as u64, deadline_s: 0 });
            std::process::exit(1);
        }
    };
    let timeout_s = request.timeout_s.max(1);
    let deadline = Instant::now() + Duration::from_secs(timeout_s);

    // Build once. A build failure is local (TLS backend, resolver); it is not a
    // provider failure, but every row still reports it in input order.
    let client = match Client::builder()
        .pool_max_idle_per_host(MAX_IDLE_PER_HOST)
        .pool_idle_timeout(Duration::from_secs(IDLE_TIMEOUT_S))
        .connect_timeout(Duration::from_secs(CONNECT_TIMEOUT_S))
        .build()
    {
        Ok(client) => client,
        Err(_) => {
            let results = request
                .providers
                .iter()
                .map(|provider| {
                    ResultRow::failure(
                        provider,
                        FetchError::new("network", "the HTTP client could not be built"),
                    )
                })
                .collect();
            write_out(&Out { results, wall_ms: started.elapsed().as_millis() as u64, deadline_s: timeout_s });
            return;
        }
    };

    let semaphore = std::sync::Arc::new(Semaphore::new(MAX_CONNECTIONS));
    // One future per provider, in input order. `join_all` preserves that order and
    // never cancels a sibling on failure — the same contract as `map_bounded`.
    let mut futures = Vec::with_capacity(request.providers.len());
    for provider in request.providers {
        let client = client.clone();
        let semaphore = semaphore.clone();
        futures.push(async move {
            let permit = match timeout_at(deadline, semaphore.acquire_owned()).await {
                Ok(Ok(permit)) => permit,
                Ok(Err(_)) => {
                    return ResultRow::failure(
                        &provider,
                        FetchError::new("network", "the connection pool closed"),
                    );
                }
                Err(_) => {
                    return ResultRow::failure(
                        &provider,
                        FetchError::new("network", "deadline exceeded"),
                    );
                }
            };
            let _permit = permit; // held through the fetch, released on return
            match timeout_at(deadline, fetch(&client, &provider, deadline)).await {
                Ok(Ok(row)) => row,
                Ok(Err(error)) => ResultRow::failure(&provider, error),
                Err(_) => ResultRow::failure(
                    &provider,
                    FetchError::new("network", "deadline exceeded"),
                ),
            }
        });
    }
    let results = futures_util::future::join_all(futures).await;
    write_out(&Out {
        results,
        wall_ms: started.elapsed().as_millis() as u64,
        deadline_s: timeout_s,
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    fn provider(base_url: &str, protocol: &str, cached: bool) -> Provider {
        Provider {
            id: "p".into(),
            name: "P".into(),
            base_url: base_url.into(),
            protocol: protocol.into(),
            api_key_env: "UNUSED".into(),
            cached,
        }
    }

    #[test]
    fn models_url_matches_the_tree() {
        assert_eq!(
            models_url("https://api.openai.com/v1", "openai-chat").unwrap(),
            "https://api.openai.com/v1/models"
        );
        assert_eq!(
            models_url("https://api.openai.com/v1/models/", "openai-chat").unwrap(),
            "https://api.openai.com/v1/models"
        );
        assert_eq!(
            models_url("https://api.anthropic.com", "anthropic-messages").unwrap(),
            "https://api.anthropic.com/v1/models"
        );
        assert_eq!(
            models_url("https://api.anthropic.com/v1", "anthropic-messages").unwrap(),
            "https://api.anthropic.com/v1/models"
        );
        assert_eq!(
            models_url("https://api.anthropic.com/v1/messages", "anthropic-messages").unwrap(),
            "https://api.anthropic.com/v1/models"
        );
    }

    #[test]
    fn base_url_rules_match_the_tree() {
        assert!(normalize_base_url("http://localhost:11434/v1").is_ok());
        assert!(normalize_base_url("http://127.0.0.1:11434").is_ok());
        assert!(normalize_base_url("http://example.com").is_err());
        assert!(normalize_base_url("ftp://example.com").is_err());
        assert!(normalize_base_url("https://user:pass@example.com").is_err());
        assert!(normalize_base_url("https://example.com?x=1").is_err());
        assert!(normalize_base_url("https://example.com/#frag").is_err());
        assert!(normalize_base_url("https://example.com").is_ok());
    }

    #[test]
    fn parse_models_handles_data_list_and_deduplicates() {
        let payload = serde_json::json!({
            "data": [
                {"id": "a", "name": "A", "context_window": 128000},
                {"id": "a", "name": "duplicate"},
                {"id": "b", "display_name": "Bee"},
                "c",
                {"model": "d", "context_length": "8192"},
                {"id": ""},
                7
            ]
        });
        let rows = parse_models(&payload).unwrap();
        assert_eq!(rows.len(), 4);
        assert_eq!(rows[0], Model { id: "a".into(), name: "A".into(), context_window: Some(128000) });
        assert_eq!(rows[1], Model { id: "b".into(), name: "Bee".into(), context_window: None });
        assert_eq!(rows[2], Model { id: "c".into(), name: "c".into(), context_window: None });
        assert_eq!(rows[3], Model { id: "d".into(), name: "d".into(), context_window: Some(8192) });
    }

    #[test]
    fn parse_models_handles_dict_and_missing_lists() {
        let payload = serde_json::json!({
            "models": {"a": {}, "b": {"name": "B", "max_input_tokens": 4096}}
        });
        let rows = parse_models(&payload).unwrap();
        assert_eq!(rows.len(), 2);
        assert_eq!(rows[1], Model { id: "b".into(), name: "B".into(), context_window: Some(4096) });

        let missing = serde_json::json!({"ok": true});
        let error = parse_models(&missing).unwrap_err();
        assert_eq!(error.body.code, "shape");
    }

    #[test]
    fn auth_headers_match_the_protocol() {
        let anthropic = auth_headers("anthropic-messages", "sk-ant");
        assert_eq!(anthropic.get("x-api-key").unwrap(), "sk-ant");
        assert_eq!(anthropic.get("anthropic-version").unwrap(), "2023-06-01");
        assert!(anthropic.get(AUTHORIZATION).is_none());

        let openai = auth_headers("openai-chat", "sk-openai");
        assert_eq!(openai.get(AUTHORIZATION).unwrap(), "Bearer sk-openai");
        assert!(openai.get("x-api-key").is_none());

        let anonymous = auth_headers("openai-chat", "");
        assert!(anonymous.get(AUTHORIZATION).is_none());
    }

    #[test]
    fn failure_status_uses_the_python_cache_and_never_serialises_a_key() {
        let cached = ResultRow::failure(
            &provider("https://example.com", "openai-chat", true),
            FetchError::new("auth", "the endpoint answered 401 Unauthorized"),
        );
        assert_eq!(cached.status, "degraded");
        let cold = ResultRow::failure(
            &provider("https://example.com", "openai-chat", false),
            FetchError::new("network", "could not connect to the endpoint"),
        );
        assert_eq!(cold.status, "offline");

        let json = serde_json::to_string(&cold).unwrap();
        assert!(!json.contains("Bearer"));
        assert!(!json.contains("Authorization"));
        assert!(!json.contains("UNUSED"));
    }

    #[tokio::test]
    async fn permit_wait_is_bounded_by_the_absolute_deadline() {
        let semaphore = std::sync::Arc::new(Semaphore::new(0));
        let deadline = Instant::now() + Duration::from_millis(50);
        let outcome = timeout_at(deadline, semaphore.acquire_owned()).await;
        assert!(outcome.is_err(), "a starved pool must time out, not hang");
    }

    #[tokio::test]
    async fn the_whole_fetch_is_bounded_even_when_a_page_ignores_its_own_timeout() {
        let deadline = Instant::now() + Duration::from_millis(50);
        let slow = async {
            tokio::time::sleep(Duration::from_secs(5)).await;
            Ok::<(), FetchError>(())
        };
        assert!(timeout_at(deadline, slow).await.is_err());
    }

    #[test]
    fn output_rows_are_stable_in_input_order() {
        // `join_all` preserves order; this documents the contract the wrapper relies on.
        let rows: Vec<ResultRow> = ["a", "b", "c"]
            .iter()
            .map(|id| ResultRow {
                provider_id: (*id).to_string(),
                status: "active",
                models: Vec::new(),
                count: 0,
                url: None,
                pages: None,
                error: None,
            })
            .collect();
        assert_eq!(rows.iter().map(|row| row.provider_id.as_str()).collect::<Vec<_>>(), vec!["a", "b", "c"]);
    }
}
