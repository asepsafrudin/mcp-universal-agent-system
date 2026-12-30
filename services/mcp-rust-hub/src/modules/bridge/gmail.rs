//! Port `servers/bridge/tools/gmail.py`: Gmail API (read + send) dengan token
//! OAuth user, refresh otomatis, dan redaksi semua error melalui `scrub()`.

use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::time::Duration;

use base64::Engine as _;
use base64::engine::general_purpose::{STANDARD, URL_SAFE};
use chrono::{DateTime, Utc};
use serde_json::{Map, Value, json};

use crate::modules::bridge::credentials as creds;
use crate::modules::bridge::pyutil;
use crate::modules::bridge::telegram::tag_untrusted;

const DEFAULT_ROOT_URL: &str = "https://gmail.googleapis.com";
const DEFAULT_TOKEN_URI: &str = "https://oauth2.googleapis.com/token";
const REQUEST_TIMEOUT_SECS: u64 = 60;
const GMAIL_SCOPE_MARKERS: [&str; 5] = [
    "gmail.modify",
    "gmail.readonly",
    "gmail.send",
    "gmail.compose",
    "mail.google.com",
];
const TOKEN_CANDIDATES: [&str; 2] = ["GMAIL_TOKEN_PATH", "GOOGLE_WORKSPACE_TOKEN_FILE"];

fn root_url() -> String {
    match env::var("BRIDGE_GMAIL_API_BASE") {
        Ok(value) if !value.is_empty() => value.trim_end_matches('/').to_string(),
        _ => DEFAULT_ROOT_URL.to_string(),
    }
}

fn resolve_token_path() -> Option<String> {
    let base_dir = creds::get("GOOGLE_WORKSPACE_CREDENTIALS_PATH");
    for name in TOKEN_CANDIDATES {
        let value = creds::get(name);
        if value.is_empty() {
            continue;
        }
        let candidate = Path::new(&value);
        if candidate.exists() {
            return Some(candidate.to_string_lossy().into_owned());
        }
        if !base_dir.is_empty() {
            let joined: PathBuf = Path::new(&base_dir).join(&value);
            if joined.exists() {
                return Some(joined.to_string_lossy().into_owned());
            }
        }
    }
    None
}

pub fn has_token() -> bool {
    resolve_token_path().is_some()
}

fn has_gmail_scope(scopes: &Value) -> bool {
    let Some(items) = scopes.as_array() else {
        return false;
    };
    items.iter().any(|scope| {
        let text = scope.as_str().unwrap_or("");
        GMAIL_SCOPE_MARKERS
            .iter()
            .any(|marker| text.contains(marker))
    })
}

fn expiry_value(document: &Map<String, Value>) -> Option<DateTime<Utc>> {
    let raw = document.get("expiry")?.as_str()?;
    DateTime::parse_from_rfc3339(raw)
        .ok()
        .map(|parsed| parsed.with_timezone(&Utc))
}

fn is_expired(document: &Map<String, Value>) -> bool {
    match expiry_value(document) {
        Some(expiry) => expiry <= Utc::now(),
        None => false,
    }
}

struct GmailService {
    token: String,
    root: String,
}

fn client() -> Result<reqwest::blocking::Client, String> {
    reqwest::blocking::Client::builder()
        .timeout(Duration::from_secs(REQUEST_TIMEOUT_SECS))
        .build()
        .map_err(|err| format!("HTTP client error: {err}"))
}

fn refresh_token(document: &mut Map<String, Value>, token_path: &str) -> Result<(), String> {
    let refresh = document
        .get("refresh_token")
        .and_then(Value::as_str)
        .unwrap_or("")
        .to_string();
    let client_id = document
        .get("client_id")
        .and_then(Value::as_str)
        .unwrap_or("")
        .to_string();
    let client_secret = document
        .get("client_secret")
        .and_then(Value::as_str)
        .unwrap_or("")
        .to_string();
    let token_uri = document
        .get("token_uri")
        .and_then(Value::as_str)
        .filter(|value| !value.is_empty())
        .unwrap_or(DEFAULT_TOKEN_URI)
        .to_string();
    let http = client()?;
    let response = http
        .post(&token_uri)
        .form(&[
            ("grant_type", "refresh_token"),
            ("client_id", client_id.as_str()),
            ("client_secret", client_secret.as_str()),
            ("refresh_token", refresh.as_str()),
        ])
        .send()
        .map_err(|err| format!("{err}"))?;
    let status = response.status();
    let text = response.text().unwrap_or_default();
    if !status.is_success() {
        return Err(format!(
            "HTTP {}: {}",
            status.as_u16(),
            pyutil::chars_prefix(&text, 300)
        ));
    }
    let payload: Value = serde_json::from_str(&text).map_err(|err| format!("{err}"))?;
    let access_token = payload
        .get("access_token")
        .and_then(Value::as_str)
        .ok_or_else(|| "missing access_token".to_string())?;
    let expires_in = payload
        .get("expires_in")
        .and_then(Value::as_i64)
        .unwrap_or(3600);
    let expiry = Utc::now() + chrono::Duration::seconds(expires_in);
    document.insert("token".to_string(), json!(access_token));
    document.insert(
        "expiry".to_string(),
        json!(expiry.format("%Y-%m-%dT%H:%M:%SZ").to_string()),
    );
    if let Ok(serialized) = serde_json::to_string(&Value::Object(document.clone())) {
        let _ = fs::write(token_path, serialized);
    }
    Ok(())
}

fn get_service() -> Result<GmailService, String> {
    let token_path = resolve_token_path().ok_or_else(|| {
        "No Gmail OAuth token file found. Set GMAIL_TOKEN_PATH (absolute path) or GOOGLE_WORKSPACE_TOKEN_FILE + GOOGLE_WORKSPACE_CREDENTIALS_PATH."
            .to_string()
    })?;
    let raw = fs::read_to_string(&token_path)
        .map_err(|err| creds::scrub(&format!("Failed to load Gmail token: {err}")))?;
    let mut document: Map<String, Value> = serde_json::from_str::<Value>(&raw)
        .map_err(|err| creds::scrub(&format!("Failed to load Gmail token: {err}")))?
        .as_object()
        .cloned()
        .ok_or_else(|| {
            creds::scrub("Failed to load Gmail token: token file is not a JSON object")
        })?;

    let scopes = document.get("scopes").cloned().unwrap_or(Value::Null);
    if !has_gmail_scope(&scopes) {
        let scopes_repr = pyutil::repr_value(&scopes);
        return Err(format!(
            "OAuth token '{token_path}' has no Gmail scope and cannot access Gmail. Granted scopes: {scopes_repr}. Re-run the OAuth flow with the Gmail scope enabled (services/modular-mcp/scripts/gmail_oauth_setup.py)."
        ));
    }

    let token_present = document
        .get("token")
        .and_then(Value::as_str)
        .map(|value| !value.is_empty())
        .unwrap_or(false);
    let valid = token_present && !is_expired(&document);
    if !valid {
        let has_refresh = document
            .get("refresh_token")
            .and_then(Value::as_str)
            .map(|value| !value.is_empty())
            .unwrap_or(false);
        if is_expired(&document) && has_refresh {
            refresh_token(&mut document, &token_path).map_err(|err| {
                creds::scrub(&format!(
                    "Gmail token expired and refresh failed: {err}. Re-run the OAuth flow (services/modular-mcp/scripts/gmail_oauth_setup.py)."
                ))
            })?;
        } else {
            return Err(
                "Gmail token is invalid and cannot be refreshed. Re-run the OAuth flow (services/modular-mcp/scripts/gmail_oauth_setup.py)."
                    .to_string(),
            );
        }
    }

    let token = document
        .get("token")
        .and_then(Value::as_str)
        .unwrap_or("")
        .to_string();
    Ok(GmailService {
        token,
        root: root_url(),
    })
}

fn header(headers: &[Value], name: &str) -> String {
    for item in headers {
        let item_name = item.get("name").and_then(Value::as_str).unwrap_or("");
        if item_name.eq_ignore_ascii_case(name) {
            return item
                .get("value")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string();
        }
    }
    String::new()
}

fn decode_body(payload: &Value) -> String {
    let mime = payload
        .get("mimeType")
        .and_then(Value::as_str)
        .unwrap_or("");
    let empty = json!({});
    let body = payload
        .get("body")
        .filter(|value| pyutil::truthy(value))
        .unwrap_or(&empty);
    let data = body.get("data").filter(|value| pyutil::truthy(value));
    if let Some(data) = data
        && mime.starts_with("text/")
    {
        let encoded = data.as_str().unwrap_or("");
        if let Ok(bytes) = URL_SAFE.decode(encoded) {
            return String::from_utf8_lossy(&bytes).into_owned();
        }
        return String::new();
    }
    if let Some(parts) = payload
        .get("parts")
        .filter(|value| pyutil::truthy(value))
        .and_then(Value::as_array)
    {
        for part in parts {
            let text = decode_body(part);
            if !text.is_empty() {
                return text;
            }
        }
    }
    String::new()
}

fn error_result(message: String, code: &str) -> Value {
    json!({"status": "error", "error": message, "error_code": code})
}

fn http_error_text(status: u16, body: &str) -> String {
    format!("HTTP {status}: {}", pyutil::chars_prefix(body, 300))
}

fn api_get(service: &GmailService, url: &str, query: &[(&str, String)]) -> Result<Value, String> {
    let http = client()?;
    let response = http
        .get(url)
        .bearer_auth(&service.token)
        .query(query)
        .send()
        .map_err(|err| creds::scrub(&format!("{err}")))?;
    let status = response.status().as_u16();
    let text = response.text().unwrap_or_default();
    if !(200..300).contains(&status) {
        return Err(creds::scrub(&http_error_text(status, &text)));
    }
    serde_json::from_str::<Value>(&text)
        .map_err(|err| creds::scrub(&format!("Bad JSON response: {err}")))
}

pub fn list_messages(max_results: i64, query: &str) -> Value {
    let service = match get_service() {
        Ok(service) => service,
        Err(error) => return error_result(error, "gmail_unavailable"),
    };
    let clamped = max_results.clamp(1, 100);
    let url = format!("{}/gmail/v1/users/me/messages", service.root);
    let listing = match api_get(
        &service,
        &url,
        &[
            ("q", query.to_string()),
            ("maxResults", clamped.to_string()),
            ("alt", "json".to_string()),
        ],
    ) {
        Ok(listing) => listing,
        Err(error) => return error_result(error, "gmail_error"),
    };
    let empty_list: Vec<Value> = Vec::new();
    let stubs = listing
        .get("messages")
        .filter(|value| pyutil::truthy(value))
        .and_then(Value::as_array)
        .unwrap_or(&empty_list);
    let mut messages = Vec::new();
    for stub in stubs {
        let stub_id = stub.get("id").cloned().unwrap_or(Value::Null);
        let Some(id) = stub_id.as_str() else {
            messages.push(json!({"id": stub_id, "error": "missing message id"}));
            continue;
        };
        let meta_url = format!("{}/gmail/v1/users/me/messages/{id}", service.root);
        let meta = match api_get(
            &service,
            &meta_url,
            &[
                ("format", "metadata".to_string()),
                ("metadataHeaders", "Subject".to_string()),
                ("metadataHeaders", "From".to_string()),
                ("metadataHeaders", "Date".to_string()),
                ("alt", "json".to_string()),
            ],
        ) {
            Ok(meta) => meta,
            Err(error) => {
                messages.push(json!({"id": stub_id, "error": error}));
                continue;
            }
        };
        let empty = json!({});
        let payload = meta
            .get("payload")
            .filter(|value| pyutil::truthy(value))
            .unwrap_or(&empty);
        let headers = payload
            .get("headers")
            .and_then(Value::as_array)
            .cloned()
            .unwrap_or_default();
        messages.push(json!({
            "id": stub_id,
            "thread_id": stub.get("threadId").cloned().unwrap_or(Value::Null),
            "subject": header(&headers, "Subject"),
            "from": header(&headers, "From"),
            "date": header(&headers, "Date"),
            "snippet": meta.get("snippet").cloned().unwrap_or_else(|| json!("")),
            "label_ids": meta.get("labelIds").cloned().unwrap_or_else(|| json!([])),
        }));
    }
    let count = messages.len();
    tag_untrusted(json!({"status": "ok", "count": count, "messages": messages}))
}

pub fn get_message(message_id: &str) -> Value {
    let service = match get_service() {
        Ok(service) => service,
        Err(error) => return error_result(error, "gmail_unavailable"),
    };
    let url = format!("{}/gmail/v1/users/me/messages/{message_id}", service.root);
    let msg = match api_get(
        &service,
        &url,
        &[("format", "full".to_string()), ("alt", "json".to_string())],
    ) {
        Ok(msg) => msg,
        Err(error) => return error_result(error, "gmail_error"),
    };
    let empty = json!({});
    let payload = msg
        .get("payload")
        .filter(|value| pyutil::truthy(value))
        .unwrap_or(&empty);
    let headers = payload
        .get("headers")
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_default();
    tag_untrusted(json!({
        "status": "ok",
        "id": msg.get("id").cloned().unwrap_or(Value::Null),
        "thread_id": msg.get("threadId").cloned().unwrap_or(Value::Null),
        "label_ids": msg.get("labelIds").cloned().unwrap_or_else(|| json!([])),
        "subject": header(&headers, "Subject"),
        "from": header(&headers, "From"),
        "to": header(&headers, "To"),
        "date": header(&headers, "Date"),
        "snippet": msg.get("snippet").cloned().unwrap_or_else(|| json!("")),
        "body_text": decode_body(payload),
    }))
}

fn build_raw_message(to: &str, subject: &str, body: &str) -> String {
    let ascii = body.is_ascii();
    let (content_type, encoding, encoded_body) = if ascii {
        ("text/plain; charset=\"us-ascii\"", "7bit", body.to_string())
    } else {
        (
            "text/plain; charset=\"utf-8\"",
            "base64",
            STANDARD.encode(body.as_bytes()),
        )
    };
    let mime = format!(
        "Content-Type: {content_type}\r\nMIME-Version: 1.0\r\nContent-Transfer-Encoding: {encoding}\r\nto: {to}\r\nsubject: {subject}\r\n\r\n{encoded_body}"
    );
    URL_SAFE.encode(mime.as_bytes())
}

pub fn send_message(to: &str, subject: &str, body: &str) -> Value {
    let service = match get_service() {
        Ok(service) => service,
        Err(error) => return error_result(error, "gmail_unavailable"),
    };
    let raw = build_raw_message(to, subject, body);
    let url = format!("{}/gmail/v1/users/me/messages/send", service.root);
    let http = match client() {
        Ok(http) => http,
        Err(error) => return error_result(creds::scrub(&error), "gmail_send_error"),
    };
    let response = match http
        .post(&url)
        .query(&[("alt", "json")])
        .bearer_auth(&service.token)
        .json(&json!({"raw": raw}))
        .send()
    {
        Ok(response) => response,
        Err(err) => {
            return error_result(creds::scrub(&format!("{err}")), "gmail_send_error");
        }
    };
    let status = response.status().as_u16();
    let text = response.text().unwrap_or_default();
    if !(200..300).contains(&status) {
        return error_result(
            creds::scrub(&http_error_text(status, &text)),
            "gmail_send_error",
        );
    }
    let sent: Value = match serde_json::from_str(&text) {
        Ok(value) => value,
        Err(err) => {
            return error_result(
                creds::scrub(&format!("Bad JSON response: {err}")),
                "gmail_send_error",
            );
        }
    };
    json!({
        "status": "sent",
        "id": sent.get("id").cloned().unwrap_or(Value::Null),
        "thread_id": sent.get("threadId").cloned().unwrap_or(Value::Null),
        "to": to,
        "subject": subject,
    })
}
