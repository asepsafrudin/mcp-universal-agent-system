//! HTTP client for the modular MCP servers.

use std::collections::HashMap;
use std::env;
use std::time::Duration;

use reqwest::blocking::Client;
use serde_json::{Value, json};

use crate::modules::orchestrator::config;

const REQUEST_ID_HEADER: &str = "X-Request-ID";

/// Error raised when a downstream server cannot be reached.
#[derive(Debug, thiserror::Error)]
pub enum ClientError {
    #[error("no URL configured for server '{0}'")]
    NotConfigured(String),
    #[error("request timed out: {0}")]
    Timeout(String),
    #[error("request failed: {0}")]
    Network(String),
    #[error("non-JSON response (HTTP {http_status}): {body}")]
    BadResponse { http_status: u16, body: String },
}

impl From<ClientError> for String {
    fn from(err: ClientError) -> String {
        err.to_string()
    }
}

/// Normalised envelope returned by `call_tool`.
#[derive(Debug, Clone, serde::Serialize, serde::Deserialize)]
pub struct ToolCallResult {
    pub server: String,
    pub tool: String,
    pub ok: bool,
    pub data: Option<Value>,
    pub error: Option<String>,
    pub error_code: Option<String>,
    pub http_status: Option<u16>,
}

/// Build request headers with observability + server-specific tokens.
fn request_headers(server: &str, request_id: Option<&str>) -> HashMap<String, String> {
    let mut headers = HashMap::new();
    if let Some(rid) = request_id {
        headers.insert(REQUEST_ID_HEADER.to_string(), rid.to_string());
    }
    // Token only sent to servers that require it (currently memory).
    if server == "memory"
        && let Ok(token) = env::var("MEMORY_MCP_TOKEN")
    {
        let token = token.trim();
        if !token.is_empty() {
            headers.insert("Authorization".to_string(), format!("Bearer {token}"));
        }
    }
    headers
}

/// Probe a server's /health endpoint.
pub fn health(server: &str, request_id: Option<&str>) -> Result<Value, ClientError> {
    let url = format!("{}/health", config::server_url(server));
    let client = Client::builder()
        .timeout(Duration::from_secs_f64(config::probe_timeout()))
        .build()
        .map_err(|e| ClientError::Network(e.to_string()))?;

    let resp = client
        .get(&url)
        .headers({
            let mut h = reqwest::header::HeaderMap::new();
            for (k, v) in request_headers(server, request_id) {
                if let (Ok(k), Ok(v)) = (
                    k.parse::<reqwest::header::HeaderName>(),
                    v.parse::<reqwest::header::HeaderValue>(),
                ) {
                    h.insert(k, v);
                }
            }
            h
        })
        .send()
        .map_err(|e| {
            if e.is_timeout() {
                ClientError::Timeout(e.to_string())
            } else {
                ClientError::Network(e.to_string())
            }
        })?;

    let status = resp.status();
    if !status.is_success() {
        return Err(ClientError::BadResponse {
            http_status: status.as_u16(),
            body: resp.text().unwrap_or_default(),
        });
    }

    let data: Value = resp
        .json()
        .map_err(|e| ClientError::Network(e.to_string()))?;
    Ok(json!({
        "server": server,
        "reachable": true,
        "status": data.get("status").and_then(Value::as_str).unwrap_or("ok"),
        "tools_available": data.get("tools_available"),
        "detail": data,
    }))
}

/// Probe downstream servers sequentially, excluding this server itself.
pub fn all_status(request_id: Option<&str>) -> Vec<Value> {
    config::known_servers()
        .into_iter()
        .filter(|name| name != config::SERVER_ID)
        .map(|name| {
            health(&name, request_id).unwrap_or_else(|err| {
                json!({
                    "server": name,
                    "reachable": false,
                    "status": "unreachable",
                    "error": err.to_string(),
                    "error_code": match err {
                        ClientError::Timeout(_) => "timeout",
                        ClientError::NotConfigured(_) => "not_configured",
                        _ => "network_error",
                    },
                })
            })
        })
        .collect()
}

/// Fetch a server's tool definitions.
pub fn list_tools(server: &str, request_id: Option<&str>) -> Value {
    let url = format!("{}/tools", config::server_url(server));
    let client = match Client::builder()
        .timeout(Duration::from_secs_f64(config::call_timeout()))
        .build()
    {
        Ok(c) => c,
        Err(e) => {
            return json!({"server": server, "error": e.to_string(), "tools": []});
        }
    };

    let resp = match client
        .get(&url)
        .headers({
            let mut h = reqwest::header::HeaderMap::new();
            for (k, v) in request_headers(server, request_id) {
                if let (Ok(k), Ok(v)) = (
                    k.parse::<reqwest::header::HeaderName>(),
                    v.parse::<reqwest::header::HeaderValue>(),
                ) {
                    h.insert(k, v);
                }
            }
            h
        })
        .send()
    {
        Ok(r) => r,
        Err(e) => {
            return json!({"server": server, "error": e.to_string(), "tools": []});
        }
    };

    let status = resp.status();
    if !status.is_success() {
        return json!({"server": server, "error": format!("HTTP {}", status.as_u16()), "tools": []});
    }

    let data: Value = match resp.json() {
        Ok(d) => d,
        Err(e) => {
            return json!({"server": server, "error": e.to_string(), "tools": []});
        }
    };

    json!({
        "server": server,
        "tools": data.get("tools").cloned().unwrap_or(json!([])),
    })
}

/// Read tool retry metadata; missing or invalid metadata always fails closed.
pub fn is_idempotent(server: &str, tool: &str, request_id: Option<&str>) -> bool {
    let url = format!("{}/tools/{}", config::server_url(server), tool);
    let client = match Client::builder()
        .timeout(Duration::from_secs_f64(config::call_timeout()))
        .build()
    {
        Ok(c) => c,
        Err(_) => return false,
    };

    let resp = match client
        .get(&url)
        .headers({
            let mut h = reqwest::header::HeaderMap::new();
            for (k, v) in request_headers(server, request_id) {
                if let (Ok(k), Ok(v)) = (
                    k.parse::<reqwest::header::HeaderName>(),
                    v.parse::<reqwest::header::HeaderValue>(),
                ) {
                    h.insert(k, v);
                }
            }
            h
        })
        .send()
    {
        Ok(r) => r,
        Err(_) => return false,
    };

    if !resp.status().is_success() {
        return false;
    }

    let definition: Value = match resp.json() {
        Ok(d) => d,
        Err(_) => return false,
    };

    definition
        .get("idempotent")
        .and_then(Value::as_bool)
        .unwrap_or(false)
}

/// Invoke a tool on a downstream server.
pub fn call_tool(
    server: &str,
    tool: &str,
    payload: Option<&Value>,
    request_id: Option<&str>,
) -> Result<ToolCallResult, ClientError> {
    let url = format!("{}/tools/call", config::server_url(server));
    let client = Client::builder()
        .timeout(Duration::from_secs_f64(config::call_timeout()))
        .build()
        .map_err(|e| ClientError::Network(e.to_string()))?;

    let mut req = client.post(&url).json(&json!({
        "tool": tool,
        "payload": payload.unwrap_or(&json!({})),
    }));

    for (k, v) in request_headers(server, request_id) {
        if let (Ok(k), Ok(v)) = (
            k.parse::<reqwest::header::HeaderName>(),
            v.parse::<reqwest::header::HeaderValue>(),
        ) {
            req = req.header(k, v);
        }
    }

    let resp = req.send().map_err(|e| {
        if e.is_timeout() {
            ClientError::Timeout(e.to_string())
        } else {
            ClientError::Network(e.to_string())
        }
    })?;

    let status = resp.status().as_u16();
    let body: Value = resp
        .json()
        .map_err(|e| ClientError::Network(e.to_string()))?;

    Ok(ToolCallResult {
        server: server.to_string(),
        tool: tool.to_string(),
        ok: body
            .get("success")
            .and_then(Value::as_bool)
            .unwrap_or(false),
        data: body.get("data").cloned(),
        error: body
            .get("error")
            .and_then(Value::as_str)
            .map(str::to_string),
        error_code: body
            .get("error_code")
            .and_then(Value::as_str)
            .map(str::to_string),
        http_status: Some(status),
    })
}

/// Ask the Decision Server to classify a task.
pub fn route_task(task: &str, request_id: Option<&str>) -> Result<Value, ClientError> {
    let result = call_tool(
        config::PLANNING_DEPENDENCY,
        "decision_classify",
        Some(&json!({"task": task})),
        request_id,
    )?;
    if !result.ok {
        return Err(ClientError::Network(format!(
            "decision server unavailable ({}): {}",
            result.error_code.unwrap_or_else(|| "unknown".to_string()),
            result
                .error
                .unwrap_or_else(|| "no error detail".to_string())
        )));
    }
    Ok(result.data.unwrap_or(json!({})))
}

/// Names of servers currently answering /health.
pub fn reachable_servers(request_id: Option<&str>) -> Vec<String> {
    all_status(request_id)
        .into_iter()
        .filter_map(|s| {
            s.get("reachable")
                .and_then(Value::as_bool)
                .filter(|&b| b)
                .and_then(|_| s.get("server").and_then(Value::as_str).map(str::to_string))
        })
        .collect()
}
