//! Hook best-effort Hindsight untuk `octofs_edit`/`octofs_patch` — paritas
//! `rust/fs-mcp/src/toolsets/octofs.rs::hindsight_status` (repo publik
//! `multiple-mcp-server-by-kimi@d522be9`), ditambah gerbang `--read-only`.
//!
//! Kontrak (Gate 0 D4, Proposal 42 Fase D):
//! - `FS_MCP_HINDSIGHT_ENABLED=false` → `{"status":"disabled"}`
//! - `--read-only`/`FS_MCP_READ_ONLY` → `{"status":"skipped","reason":"read-only"}`
//! - tanpa `FS_MCP_HINDSIGHT_URL` → `{"status":"skipped","reason":...}` (audit saja)
//! - URL diset → POST hasil ke route memory; kegagalan hanya dilaporkan pada
//!   field `hindsight` dan tidak pernah menggagalkan operasi file.

use std::time::Duration;

use serde_json::{Value, json};

use crate::modules::fs::config;

pub fn status(
    tool: &str,
    path: &str,
    root: Option<&str>,
    result: &Value,
    action_taken: String,
) -> Value {
    let cfg = config::load();
    if !cfg.hindsight_enabled {
        return json!({ "status": "disabled" });
    }
    if cfg.read_only {
        return json!({ "status": "skipped", "reason": "read-only" });
    }
    let Some(url) = cfg.hindsight_url.as_deref() else {
        return json!({ "status": "skipped", "reason": "no hindsight url configured" });
    };

    let payload = json!({
        "tool": tool,
        "path": path,
        "root": root,
        "result": result,
        "action_taken": action_taken,
    });
    let client = match reqwest::blocking::Client::builder()
        .timeout(Duration::from_secs_f64(
            cfg.hindsight_timeout_seconds.max(0.1),
        ))
        .build()
    {
        Ok(client) => client,
        Err(err) => return json!({ "status": "error", "error": err.to_string() }),
    };

    match client.post(url).json(&payload).send() {
        Ok(response) => {
            let status = response.status();
            match response.json::<Value>() {
                Ok(value) => value,
                Err(err) => json!({
                    "status": "error",
                    "error": format!("invalid hindsight response (HTTP {}): {err}", status.as_u16()),
                }),
            }
        }
        Err(err) => json!({ "status": "error", "error": err.to_string() }),
    }
}
