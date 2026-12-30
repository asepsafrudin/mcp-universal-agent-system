//! Tool web & crawler modul `core`: `http_request` dan `rust_scrape_url`.
//! Paritas `servers/core/tools/web.py` (SSRF protection IPv4/IPv6 + redirect check).

use std::io::Read;
use std::net::{IpAddr, Ipv4Addr, Ipv6Addr, SocketAddr, ToSocketAddrs};
use std::time::Duration;

use reqwest::Method;
use reqwest::blocking::Client;
use reqwest::redirect::Policy;
use serde_json::{Map, Value, json};
use uuid::Uuid;

use crate::modules::core::pathguard::{coerce_int, scrub_sensitive_data, tag_untrusted};
use crate::outcome::ToolOutcome;

const ALLOWED_METHODS: [&str; 7] = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"];
const BLOCKED_HOSTS: [&str; 6] = [
    "localhost",
    "127.0.0.1",
    "0.0.0.0",
    "::1",
    "169.254.169.254",
    "metadata.google.internal",
];
const BLOCKED_SUFFIXES: [&str; 3] = [".localhost", ".internal", ".local"];
const STRIPPED_HEADERS: [&str; 4] = ["host", "content-length", "transfer-encoding", "connection"];
const MAX_RESPONSE_SIZE: usize = 10 * 1024 * 1024;
const DEFAULT_TIMEOUT: i64 = 30;
const MAX_REDIRECTS: usize = 5;

fn fail(msg: &str, code: &str) -> ToolOutcome {
    let scrubbed = scrub_sensitive_data(msg);
    let truncated: String = scrubbed.chars().take(500).collect();
    ToolOutcome::failure(truncated, code)
}

fn ipv4_is_forbidden(ip: Ipv4Addr) -> bool {
    let oct = ip.octets();
    let is_cgnat = oct[0] == 100 && (oct[1] & 0b1100_0000) == 64;
    let is_ietf_proto = oct[0] == 192 && oct[1] == 0 && oct[2] == 0;
    let is_benchmark = oct[0] == 198 && (oct[1] == 18 || oct[1] == 19);
    let is_reserved = oct[0] >= 240;
    ip.is_loopback()
        || ip.is_private()
        || ip.is_link_local()
        || ip.is_multicast()
        || ip.is_broadcast()
        || ip.is_documentation()
        || ip.is_unspecified()
        || is_cgnat
        || is_ietf_proto
        || is_benchmark
        || is_reserved
}

fn ipv6_is_forbidden(ip: Ipv6Addr) -> bool {
    if let Some(mapped) = ip.to_ipv4_mapped()
        && ipv4_is_forbidden(mapped)
    {
        return true;
    }
    let segs = ip.segments();
    // 6to4 (2002::/16) & Teredo (2001::/32)
    if segs[0] == 0x2002 || (segs[0] == 0x2001 && segs[1] == 0x0000) {
        return true;
    }
    let is_ula = (segs[0] & 0xfe00) == 0xfc00;
    let is_link_local = (segs[0] & 0xffc0) == 0xfe80;
    ip.is_loopback() || ip.is_unspecified() || ip.is_multicast() || is_ula || is_link_local
}

pub fn ip_is_forbidden(ip: IpAddr) -> bool {
    match ip {
        IpAddr::V4(v4) => ipv4_is_forbidden(v4),
        IpAddr::V6(v6) => ipv6_is_forbidden(v6),
    }
}

fn parse_legacy_ipv4(host: &str) -> Option<Ipv4Addr> {
    if let Ok(v4) = host.parse::<Ipv4Addr>() {
        return Some(v4);
    }
    if let Some(hex) = host.strip_prefix("0x").or_else(|| host.strip_prefix("0X"))
        && let Ok(val) = u32::from_str_radix(hex, 16)
    {
        return Some(Ipv4Addr::from(val));
    }
    if host.chars().all(|c| c.is_ascii_digit())
        && let Ok(val) = host.parse::<u32>()
    {
        return Some(Ipv4Addr::from(val));
    }
    None
}

fn parse_ip_literal(host: &str) -> Option<IpAddr> {
    let stripped = host.trim_start_matches('[').trim_end_matches(']');
    if let Ok(ip) = stripped.parse::<IpAddr>() {
        return Some(ip);
    }
    parse_legacy_ipv4(stripped).map(IpAddr::V4)
}

fn validate_url(raw_url: &str) -> Result<reqwest::Url, (&'static str, String)> {
    let parsed = reqwest::Url::parse(raw_url)
        .map_err(|e| ("SSRF_BLOCKED", format!("URL validation error: {e}")))?;
    let scheme = parsed.scheme();
    if scheme != "http" && scheme != "https" {
        return Err((
            "SCHEME_NOT_ALLOWED",
            format!("SCHEME_NOT_ALLOWED: scheme '{scheme}' not allowed"),
        ));
    }
    let Some(host_raw) = parsed.host_str() else {
        return Err(("SSRF_BLOCKED", "Invalid URL: no host".to_string()));
    };
    let host = host_raw.trim().to_ascii_lowercase();
    let host = host.trim_end_matches('.');
    if host.is_empty() {
        return Err(("SSRF_BLOCKED", "Invalid URL: no host".to_string()));
    }
    if BLOCKED_HOSTS.contains(&host) || BLOCKED_SUFFIXES.iter().any(|s| host.ends_with(s)) {
        return Err((
            "SSRF_BLOCKED",
            format!("SSRF_BLOCKED: host '{host}' is blocked for security"),
        ));
    }
    if let Some(ip) = parse_ip_literal(host)
        && ip_is_forbidden(ip)
    {
        return Err((
            "SSRF_BLOCKED",
            format!("SSRF_BLOCKED: non-public IP '{host}' is blocked"),
        ));
    }
    Ok(parsed)
}

fn resolve_safe_addr(url: &reqwest::Url) -> Result<Option<(String, SocketAddr)>, String> {
    let host = url.host_str().unwrap_or("");
    let port = url.port_or_known_default().unwrap_or(80);
    if let Some(ip) = parse_ip_literal(host) {
        if ip_is_forbidden(ip) {
            return Err("SSRF_BLOCKED: non-public IP".to_string());
        }
        return Ok(None);
    }
    let addrs = (host, port)
        .to_socket_addrs()
        .map_err(|e| format!("DNS resolution failed: {e}"))?;
    for addr in addrs {
        if !ip_is_forbidden(addr.ip()) {
            return Ok(Some((host.to_string(), addr)));
        }
    }
    Err("SSRF_BLOCKED: host resolves only to non-public addresses".to_string())
}

pub fn http_request(args: &Value) -> ToolOutcome {
    let Some(raw_url) = args
        .get("url")
        .and_then(Value::as_str)
        .filter(|s| !s.is_empty())
    else {
        return ToolOutcome::failure("Missing required parameter: url", "MISSING_PARAMETERS");
    };
    let timeout = match coerce_int(args.get("timeout"), DEFAULT_TIMEOUT, 1, 60) {
        Ok(t) => t as u64,
        Err(_) => {
            return fail(
                "Parameter 'timeout' must be an integer",
                "INVALID_PARAMETER",
            );
        }
    };
    let method_str = args
        .get("method")
        .and_then(Value::as_str)
        .unwrap_or("GET")
        .to_ascii_uppercase();
    if !ALLOWED_METHODS.contains(&method_str.as_str()) {
        return fail(
            &format!("Method '{method_str}' not allowed"),
            "METHOD_NOT_ALLOWED",
        );
    }

    let mut current_url = match validate_url(raw_url) {
        Ok(u) => u,
        Err((code, msg)) => return fail(&msg, code),
    };
    let mut current_method = Method::from_bytes(method_str.as_bytes()).unwrap_or(Method::GET);
    let mut body_data = args.get("data").and_then(Value::as_str).map(str::to_string);
    let mut body_json = args.get("json_data").cloned().filter(|v| !v.is_null());

    for hop in 0..=MAX_REDIRECTS {
        let resolved_pin = match resolve_safe_addr(&current_url) {
            Ok(p) => p,
            Err(e) => {
                let code = if e.contains("SSRF_BLOCKED") {
                    "SSRF_BLOCKED"
                } else {
                    "HTTP_REQUEST_ERROR"
                };
                return fail(&e, code);
            }
        };

        let mut builder = Client::builder()
            .timeout(Duration::from_secs(timeout))
            .redirect(Policy::none())
            .no_proxy();
        if let Some((ref host, addr)) = resolved_pin {
            builder = builder.resolve(host, addr);
        }
        let client = match builder.build() {
            Ok(c) => c,
            Err(e) => return fail(&e.to_string(), "HTTP_REQUEST_ERROR"),
        };

        let mut req = client.request(current_method.clone(), current_url.clone());
        req = req.header("User-Agent", "MCP-Core-Server/1.0");
        if let Some(hdrs) = args.get("headers").and_then(Value::as_object) {
            for (k, v) in hdrs {
                let kl = k.to_ascii_lowercase();
                if !STRIPPED_HEADERS.contains(&kl.as_str())
                    && !kl.starts_with("proxy-")
                    && let Some(vs) = v.as_str()
                {
                    req = req.header(k, vs);
                }
            }
        }
        if let Some(ref j) = body_json {
            req = req.json(j);
        } else if let Some(ref d) = body_data {
            req = req.body(d.clone());
        }

        let mut resp = match req.send() {
            Ok(r) => r,
            Err(e) => {
                if e.is_timeout() {
                    return fail(
                        &format!("Request timed out after {timeout} seconds"),
                        "HTTP_TIMEOUT",
                    );
                }
                return fail(&format!("Client error: {e}"), "HTTP_REQUEST_ERROR");
            }
        };

        let status = resp.status().as_u16();
        if matches!(status, 301 | 302 | 303 | 307 | 308)
            && let Some(loc) = resp.headers().get("location").and_then(|v| v.to_str().ok())
        {
            if hop >= MAX_REDIRECTS {
                return fail("Too many redirects", "TOO_MANY_REDIRECTS");
            }
            let next_url = match current_url.join(loc) {
                Ok(u) => u,
                Err(e) => return fail(&format!("Redirect blocked: {e}"), "SSRF_BLOCKED"),
            };
            if let Err((_, msg)) = validate_url(next_url.as_str()) {
                return fail(&format!("Redirect blocked: {msg}"), "SSRF_BLOCKED");
            }
            if status == 303 || ((status == 301 || status == 302) && current_method == Method::POST)
            {
                current_method = Method::GET;
                body_data = None;
                body_json = None;
            }
            current_url = next_url;
            continue;
        }

        if let Some(cl) = resp.content_length()
            && (cl as usize) > MAX_RESPONSE_SIZE
        {
            return fail(
                &format!("Response too large: {cl} bytes"),
                "RESPONSE_TOO_LARGE",
            );
        }

        let mut resp_headers = Map::new();
        for (k, v) in resp.headers() {
            if let Ok(vs) = v.to_str() {
                resp_headers.insert(k.to_string(), Value::String(vs.to_string()));
            }
        }

        let mut buf = Vec::new();
        let mut chunk = [0u8; 16384];
        let mut truncated = false;
        loop {
            match resp.read(&mut chunk) {
                Ok(0) => break,
                Ok(n) => {
                    let rem = MAX_RESPONSE_SIZE - buf.len();
                    if n > rem {
                        buf.extend_from_slice(&chunk[..rem]);
                        truncated = true;
                        break;
                    }
                    buf.extend_from_slice(&chunk[..n]);
                }
                Err(e) => return fail(&e.to_string(), "HTTP_REQUEST_ERROR"),
            }
        }
        let content = String::from_utf8_lossy(&buf).into_owned();
        let content_len = content.chars().count();
        let mut result = Map::new();
        result.insert("success".into(), Value::Bool(true));
        result.insert("status".into(), json!(status));
        result.insert("headers".into(), Value::Object(resp_headers));
        result.insert("content".into(), Value::String(content));
        result.insert("content_length".into(), json!(content_len));
        result.insert("truncated".into(), Value::Bool(truncated));
        return ToolOutcome::success(tag_untrusted(result, &["content"]));
    }

    fail("Too many redirects", "TOO_MANY_REDIRECTS")
}

pub fn rust_scrape_url(args: &Value) -> ToolOutcome {
    let url = args.get("url").and_then(Value::as_str).unwrap_or("").trim();
    if url.is_empty() {
        return ToolOutcome::failure("Missing required parameter: url", "MISSING_PARAMETERS");
    }
    let timeout_secs = coerce_int(args.get("timeout_secs"), 15, 1, 30).unwrap_or(15);
    let max_chars = coerce_int(args.get("max_chars"), 16000, 100, 200000).unwrap_or(16000);
    let crawler_url = std::env::var("RUST_CRAWLER_URL")
        .ok()
        .filter(|s| !s.trim().is_empty())
        .unwrap_or_else(|| "http://127.0.0.1:8110".to_string());
    let crawler_url = crawler_url.trim_end_matches('/');
    let internal_token = std::env::var("RUST_CRAWLER_INTERNAL_TOKEN")
        .unwrap_or_default()
        .trim()
        .to_string();
    let req_id = format!("ide-{}", &Uuid::new_v4().simple().to_string()[..12]);

    let client = match Client::builder()
        .timeout(Duration::from_secs((timeout_secs + 5) as u64))
        .no_proxy()
        .build()
    {
        Ok(c) => c,
        Err(e) => {
            return ToolOutcome::failure(
                format!(
                    "rust-crawler unavailable: {}",
                    scrub_sensitive_data(&e.to_string())
                ),
                "CRAWLER_UNAVAILABLE",
            );
        }
    };

    let mut req = client
        .post(format!("{crawler_url}/v1/scrape"))
        .header("X-Request-Id", &req_id)
        .json(&json!({
            "url": url,
            "timeout_secs": timeout_secs,
            "max_chars": max_chars,
        }));
    if !internal_token.is_empty() {
        req = req.header("X-Internal-Token", internal_token);
    }

    let resp = match req.send() {
        Ok(r) => r,
        Err(e) => {
            let msg: String = scrub_sensitive_data(&e.to_string())
                .chars()
                .take(200)
                .collect();
            return ToolOutcome::failure(
                format!("rust-crawler unavailable: {msg}"),
                "CRAWLER_UNAVAILABLE",
            );
        }
    };
    let status = resp.status().as_u16();
    let data: Value = resp.json().unwrap_or_else(|_| json!({}));
    if status != 200 {
        let err_msg = data
            .get("error")
            .and_then(Value::as_str)
            .map(str::to_string)
            .unwrap_or_else(|| format!("HTTP {status}"));
        let code = data
            .get("code")
            .and_then(Value::as_str)
            .unwrap_or("SCRAPE_FAILED");
        return ToolOutcome::failure(err_msg, code);
    }

    let markdown = data
        .get("markdown")
        .and_then(Value::as_str)
        .unwrap_or("")
        .to_string();
    let orig_len = data
        .get("original_length")
        .and_then(Value::as_u64)
        .unwrap_or(markdown.chars().count() as u64);

    let mut result = Map::new();
    result.insert(
        "schema_version".into(),
        data.get("schema_version")
            .cloned()
            .unwrap_or_else(|| json!("1.0")),
    );
    result.insert(
        "trust".into(),
        data.get("trust")
            .cloned()
            .unwrap_or_else(|| json!("untrusted_external")),
    );
    result.insert(
        "request_id".into(),
        data.get("request_id")
            .cloned()
            .unwrap_or_else(|| json!(req_id)),
    );
    result.insert(
        "url".into(),
        data.get("url").cloned().unwrap_or_else(|| json!(url)),
    );
    result.insert(
        "final_url".into(),
        data.get("final_url").cloned().unwrap_or_else(|| json!(url)),
    );
    result.insert(
        "status_code".into(),
        data.get("status_code")
            .cloned()
            .unwrap_or_else(|| json!(200)),
    );
    result.insert(
        "title".into(),
        data.get("title").cloned().unwrap_or(Value::Null),
    );
    result.insert("markdown".into(), Value::String(markdown));
    result.insert(
        "truncated".into(),
        json!(
            data.get("truncated")
                .and_then(Value::as_bool)
                .unwrap_or(false)
        ),
    );
    result.insert("original_length".into(), json!(orig_len));

    ToolOutcome::success(tag_untrusted(result, &["markdown"]))
}
