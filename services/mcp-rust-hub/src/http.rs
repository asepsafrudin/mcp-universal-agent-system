//! Transport HTTP/axum untuk dual-run dengan server Python (`/health`, `/tools`,
//! `/tools/call`, `/messages/`, `/registry`, `/stats`).

use std::collections::HashMap;

use axum::body::Bytes;
use axum::extract::{Path, Query, State};
use axum::http::StatusCode;
use axum::response::{IntoResponse, Response};
use axum::routing::{get, post};
use axum::{Json, Router};
use serde::Deserialize;
use serde_json::{Value, json};

use crate::hub::Hub;
use crate::modules::Module;
use crate::modules::bridge::tools as bridge_tools;
use crate::modules::knowledge::db as knowledge_db;
use crate::modules::memory::db as memory_db;
use crate::modules::memory::hindsight as memory_hindsight;
use crate::modules::orchestrator::tools as orchestrator_tools;
use crate::modules::skills::db as skills_db;

#[derive(Debug, Deserialize)]
pub struct ToolCallRequest {
    pub tool: String,
    #[serde(default)]
    pub payload: Value,
}

pub fn router(hub: Hub) -> Router {
    let mut app = Router::new()
        .route("/health", get(health))
        .route("/health/live", get(health))
        .route("/health/ready", get(ready))
        .route("/tools", get(list_tools))
        .route("/tools/call", post(call_tool))
        .route("/tools/{tool_name}", get(get_tool))
        .route("/messages/", post(mcp_messages))
        .route("/registry", get(registry))
        .route("/stats", get(stats));
    // Route Hindsight hanya untuk modul `memory` (Gate 0 D3); modul lain → 404.
    if hub.module() == Module::Memory {
        app = app.route("/hindsight/experience", post(hindsight_experience));
    }
    app.with_state(hub)
}

/// `POST /hindsight/experience` — hook retain/reflect dari modul `fs`
/// (paritas `servers/memory/server.py` repo publik).
async fn hindsight_experience(body: Bytes) -> Response {
    let payload: Value = match serde_json::from_slice(&body) {
        Ok(value @ Value::Object(_)) => value,
        Ok(_) => {
            return (
                StatusCode::BAD_REQUEST,
                Json(json!({
                    "status": "error",
                    "error": "invalid json: payload must be an object"
                })),
            )
                .into_response();
        }
        Err(err) => {
            return (
                StatusCode::BAD_REQUEST,
                Json(json!({
                    "status": "error",
                    "error": format!("invalid json: {err}")
                })),
            )
                .into_response();
        }
    };
    match tokio::task::spawn_blocking(move || memory_hindsight::retain(&payload)).await {
        Ok(value) => Json(value).into_response(),
        Err(err) => (
            StatusCode::INTERNAL_SERVER_ERROR,
            Json(json!({"status": "error", "error": err.to_string()})),
        )
            .into_response(),
    }
}

async fn health(State(hub): State<Hub>) -> Json<Value> {
    let names = hub.tool_names();
    Json(json!({
        "status": "ok",
        "server": hub.module().id(),
        "tools_available": names.len(),
        "tools": names,
    }))
}

async fn ready() -> Json<Value> {
    Json(json!({"status": "ready"}))
}

async fn list_tools(State(hub): State<Hub>) -> Json<Value> {
    let tools = hub.http_tool_definitions();
    Json(json!({
        "tools": tools,
        "count": hub.tool_defs().len(),
    }))
}

async fn get_tool(
    State(hub): State<Hub>,
    Path(tool_name): Path<String>,
) -> Result<Json<Value>, Response> {
    let definitions = hub.http_tool_definitions();
    match definitions.into_iter().find(|definition| {
        definition.get("name").and_then(Value::as_str) == Some(tool_name.as_str())
    }) {
        Some(definition) => Ok(Json(definition)),
        None => Err((
            StatusCode::NOT_FOUND,
            Json(json!({"detail": format!("Tool '{tool_name}' not found")})),
        )
            .into_response()),
    }
}

async fn call_tool(State(hub): State<Hub>, Json(request): Json<ToolCallRequest>) -> Json<Value> {
    let arguments = if request.payload.is_null() {
        json!({})
    } else {
        request.payload
    };
    let outcome = hub.execute(&request.tool, arguments).await;
    Json(json!({
        "success": outcome.success,
        "data": outcome.data,
        "error": outcome.error,
        "error_code": outcome.error_code,
        "context": outcome.context.unwrap_or_else(|| json!({})),
    }))
}

async fn mcp_messages(State(hub): State<Hub>, Json(request): Json<Value>) -> Json<Value> {
    let method = request.get("method").and_then(Value::as_str).unwrap_or("");
    let params = request
        .get("params")
        .and_then(Value::as_object)
        .cloned()
        .unwrap_or_default();
    let request_id = request.get("id").cloned().unwrap_or(Value::Null);

    match method {
        "tools/call" => {
            let tool_name = params
                .get("name")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string();
            let arguments = params
                .get("arguments")
                .and_then(Value::as_object)
                .map(|map| Value::Object(map.clone()))
                .unwrap_or_else(|| json!({}));
            let outcome = hub.execute(&tool_name, arguments).await;
            if outcome.success {
                let data = outcome.data.unwrap_or(Value::Null);
                let text = serde_json::to_string_pretty(&data).unwrap_or_else(|_| data.to_string());
                Json(json!({
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "content": [{"type": "text", "text": text}]
                    }
                }))
            } else {
                let error = outcome
                    .error
                    .unwrap_or_else(|| "Tool execution failed".to_string());
                Json(json!({
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {
                        "code": -32603,
                        "message": error,
                        "data": {"error_code": outcome.error_code}
                    }
                }))
            }
        }
        "tools/list" => Json(json!({
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {"tools": hub.http_tool_definitions()}
        })),
        other => Json(json!({
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {
                "code": -32601,
                "message": format!("Method '{other}' not found")
            }
        })),
    }
}

async fn registry(State(hub): State<Hub>) -> Json<Value> {
    Json(hub.registry_info())
}

async fn stats(
    State(hub): State<Hub>,
    Query(query): Query<HashMap<String, String>>,
) -> Json<Value> {
    let namespace = query.get("namespace").cloned();
    let module = hub.module();
    let result = tokio::task::spawn_blocking(move || match module {
        Module::Bridge => bridge_tools::bridge_stats(namespace.as_deref()),
        Module::Skills => {
            let conn = skills_db::get_connection().map_err(|err| err.to_string())?;
            skills_db::get_stats(&conn, namespace.as_deref())
        }
        Module::Knowledge => {
            let conn = knowledge_db::get_connection().map_err(|err| err.to_string())?;
            knowledge_db::get_stats(&conn, namespace.as_deref())
        }
        Module::Memory => memory_db::get_memory_stats(namespace.as_deref(), None),
        Module::Orchestrator => orchestrator_tools::orchestrator_stats(namespace.as_deref()),
        Module::Fs => Ok(json!({"success": true, "module": "fs", "stateless": true})),
        Module::Document => Ok(json!({"success": true, "module": "document", "stateless": true})),
        Module::Core => Ok(json!({"success": true, "module": "core", "stateless": true})),
        Module::Legal => Ok(json!({"success": true, "module": "legal", "stateless": true})),
        Module::Ula => Ok(json!({"success": true, "module": "ula", "stateless": true})),
        Module::Office => Ok(json!({"success": true, "module": "office", "stateless": true})),
    })
    .await
    .unwrap_or_else(|err| Err(format!("task join error: {err}")));
    match result {
        Ok(value) => Json(value),
        Err(error) => Json(json!({"success": false, "error": error, "error_code": "STATS_ERROR"})),
    }
}
