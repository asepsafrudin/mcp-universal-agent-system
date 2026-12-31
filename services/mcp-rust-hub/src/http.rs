//! Transport HTTP/axum untuk dual-run dengan server Python (`/health`, `/tools`,
//! `/tools/call`, `/messages/`, `/registry`, `/stats`).

use std::collections::HashMap;
use std::convert::Infallible;
use std::pin::Pin;
use std::sync::Arc;
use std::task::{Context, Poll};

use axum::body::Bytes;
use axum::extract::{Path, Query, State};
use axum::http::StatusCode;
use axum::response::sse::{Event, KeepAlive, Sse};
use axum::response::{IntoResponse, Response};
use axum::routing::{get, post};
use axum::{Json, Router};
use futures_core::Stream;
use serde::Deserialize;
use serde_json::{Value, json};
use tokio::sync::{Mutex, mpsc};
use uuid::Uuid;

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

#[derive(Clone)]
struct HttpState {
    hub: Hub,
    sse_sessions: Arc<Mutex<HashMap<String, mpsc::Sender<Event>>>>,
}

struct SseSessionStream {
    rx: mpsc::Receiver<Event>,
    session_id: String,
    sessions: Arc<Mutex<HashMap<String, mpsc::Sender<Event>>>>,
}

impl Stream for SseSessionStream {
    type Item = Result<Event, Infallible>;

    fn poll_next(mut self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Option<Self::Item>> {
        self.rx.poll_recv(cx).map(|opt| opt.map(Ok))
    }
}

impl Drop for SseSessionStream {
    fn drop(&mut self) {
        let session_id = self.session_id.clone();
        let sessions = Arc::clone(&self.sessions);
        if let Ok(mut guard) = sessions.try_lock() {
            guard.remove(&session_id);
        } else {
            tokio::spawn(async move {
                sessions.lock().await.remove(&session_id);
            });
        }
    }
}

pub fn router(hub: Hub) -> Router {
    let module = hub.module();
    let state = HttpState {
        hub,
        sse_sessions: Arc::new(Mutex::new(HashMap::new())),
    };
    let mut app = Router::new()
        .route("/health", get(health))
        .route("/health/live", get(health))
        .route("/health/ready", get(ready))
        .route("/tools", get(list_tools))
        .route("/tools/call", post(call_tool))
        .route("/tools/{tool_name}", get(get_tool))
        .route("/sse", get(mcp_sse))
        .route("/messages/", post(mcp_messages))
        .route("/registry", get(registry))
        .route("/stats", get(stats));
    // Route Hindsight hanya untuk modul `memory` (Gate 0 D3); modul lain → 404.
    if module == Module::Memory {
        app = app.route("/hindsight/experience", post(hindsight_experience));
    }
    app.with_state(state)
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

async fn health(State(state): State<HttpState>) -> Json<Value> {
    let names = state.hub.tool_names();
    Json(json!({
        "status": "ok",
        "server": state.hub.module().id(),
        "tools_available": names.len(),
        "tools": names,
    }))
}

async fn ready() -> Json<Value> {
    Json(json!({"status": "ready"}))
}

async fn list_tools(State(state): State<HttpState>) -> Json<Value> {
    let tools = state.hub.http_tool_definitions();
    Json(json!({
        "tools": tools,
        "count": state.hub.tool_defs().len(),
    }))
}

async fn get_tool(
    State(state): State<HttpState>,
    Path(tool_name): Path<String>,
) -> Result<Json<Value>, Response> {
    let definitions = state.hub.http_tool_definitions();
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

async fn call_tool(State(state): State<HttpState>, Json(request): Json<ToolCallRequest>) -> Json<Value> {
    let arguments = if request.payload.is_null() {
        json!({})
    } else {
        request.payload
    };
    let outcome = state.hub.execute(&request.tool, arguments).await;
    Json(json!({
        "success": outcome.success,
        "data": outcome.data,
        "error": outcome.error,
        "error_code": outcome.error_code,
        "context": outcome.context.unwrap_or_else(|| json!({})),
    }))
}

async fn mcp_sse(State(state): State<HttpState>) -> impl IntoResponse {
    let session_id = Uuid::new_v4().to_string();
    let (tx, rx) = mpsc::channel::<Event>(64);
    let endpoint_event = Event::default()
        .event("endpoint")
        .data(format!("/messages/?session_id={session_id}"));
    let _ = tx.try_send(endpoint_event);
    state
        .sse_sessions
        .lock()
        .await
        .insert(session_id.clone(), tx);
    Sse::new(SseSessionStream {
        rx,
        session_id,
        sessions: Arc::clone(&state.sse_sessions),
    })
    .keep_alive(KeepAlive::default())
}

async fn handle_jsonrpc(hub: &Hub, request: &Value) -> Option<Value> {
    let method = request.get("method").and_then(Value::as_str).unwrap_or("");
    let params = request
        .get("params")
        .and_then(Value::as_object)
        .cloned()
        .unwrap_or_default();
    let request_id = request.get("id").cloned();

    // JSON-RPC notification (tanpa `id`) tidak menghasilkan respons balik.
    if method.starts_with("notifications/") || request_id.is_none() {
        return None;
    }
    let request_id = request_id.unwrap_or(Value::Null);

    let response = match method {
        "initialize" => json!({
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {}
                },
                "serverInfo": {
                    "name": format!("mcp-rust-hub-{}", hub.module().id()),
                    "version": env!("CARGO_PKG_VERSION")
                }
            }
        }),
        "ping" => json!({
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {}
        }),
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
                json!({
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {
                        "content": [{"type": "text", "text": text}]
                    }
                })
            } else {
                let error = outcome
                    .error
                    .unwrap_or_else(|| "Tool execution failed".to_string());
                json!({
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "error": {
                        "code": -32603,
                        "message": error,
                        "data": {"error_code": outcome.error_code}
                    }
                })
            }
        }
        "tools/list" => json!({
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {"tools": hub.mcp_tool_definitions()}
        }),
        other => json!({
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {
                "code": -32601,
                "message": format!("Method '{other}' not found")
            }
        }),
    };
    Some(response)
}

async fn mcp_messages(
    State(state): State<HttpState>,
    Query(query): Query<HashMap<String, String>>,
    Json(request): Json<Value>,
) -> Response {
    let maybe_response = handle_jsonrpc(&state.hub, &request).await;
    if let Some(session_id) = query.get("session_id") {
        let sender = { state.sse_sessions.lock().await.get(session_id).cloned() };
        let Some(tx) = sender else {
            return (
                StatusCode::NOT_FOUND,
                Json(json!({"error": "SSE session not found"})),
            )
                .into_response();
        };
        if let Some(resp) = maybe_response {
            let payload = serde_json::to_string(&resp).unwrap_or_else(|_| resp.to_string());
            if tx
                .send(Event::default().event("message").data(payload))
                .await
                .is_err()
            {
                state.sse_sessions.lock().await.remove(session_id);
                return (
                    StatusCode::GONE,
                    Json(json!({"error": "SSE session closed"})),
                )
                    .into_response();
            }
        }
        return (StatusCode::ACCEPTED, "Accepted").into_response();
    }
    Json(maybe_response.unwrap_or_else(|| json!({"jsonrpc": "2.0", "result": {}}))).into_response()
}

async fn registry(State(state): State<HttpState>) -> Json<Value> {
    Json(state.hub.registry_info())
}

async fn stats(
    State(state): State<HttpState>,
    Query(query): Query<HashMap<String, String>>,
) -> Json<Value> {
    let namespace = query.get("namespace").cloned();
    let module = state.hub.module();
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

#[cfg(test)]
mod tests {
    use super::*;
    use tokio::io::{AsyncBufReadExt, AsyncWriteExt, BufReader};
    use tokio::net::{TcpListener, TcpStream};

    async fn spawn_ula_server() -> std::net::SocketAddr {
        let hub = Hub::new(Module::Ula).expect("Hub::new(Module::Ula) harus berhasil");
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let addr = listener.local_addr().unwrap();
        tokio::spawn(async move {
            let _ = axum::serve(listener, router(hub)).await;
        });
        addr
    }

    async fn send_http_post(
        addr: std::net::SocketAddr,
        path: &str,
        body: &Value,
    ) -> (u16, String) {
        let mut stream = TcpStream::connect(addr).await.unwrap();
        let payload = serde_json::to_string(body).unwrap();
        let req = format!(
            "POST {path} HTTP/1.1\r\nHost: {addr}\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{payload}",
            payload.len()
        );
        stream.write_all(req.as_bytes()).await.unwrap();
        let mut reader = BufReader::new(stream);
        let mut status_line = String::new();
        reader.read_line(&mut status_line).await.unwrap();
        let status = status_line
            .split_whitespace()
            .nth(1)
            .and_then(|s| s.parse::<u16>().ok())
            .unwrap_or(0);
        let mut line = String::new();
        loop {
            line.clear();
            let n = reader.read_line(&mut line).await.unwrap();
            if n == 0 || line == "\r\n" || line == "\n" {
                break;
            }
        }
        let mut resp_body = String::new();
        tokio::io::AsyncReadExt::read_to_string(&mut reader, &mut resp_body)
            .await
            .unwrap();
        (status, resp_body)
    }

    #[test]
    fn mcp_tool_definitions_expose_input_schema() {
        let hub = Hub::new(Module::Ula).expect("Hub::new(Module::Ula)");
        let tools = hub.mcp_tool_definitions();
        assert!(!tools.is_empty(), "ULA harus memiliki minimal 1 tool");
        for tool in tools {
            assert!(tool.get("name").and_then(Value::as_str).is_some());
            assert!(tool.get("inputSchema").is_some(), "harus ada inputSchema");
        }
    }

    #[tokio::test]
    async fn sse_handshake_and_messages_roundtrip() {
        let addr = spawn_ula_server().await;

        // 1. Buka koneksi GET /sse dan baca event `endpoint`
        let mut sse_stream = TcpStream::connect(addr).await.unwrap();
        let get_req = format!("GET /sse HTTP/1.1\r\nHost: {addr}\r\nAccept: text/event-stream\r\n\r\n");
        sse_stream.write_all(get_req.as_bytes()).await.unwrap();
        let mut sse_reader = BufReader::new(sse_stream);

        let mut header_line = String::new();
        sse_reader.read_line(&mut header_line).await.unwrap();
        assert!(header_line.contains("200"), "GET /sse harus 200: {header_line}");
        loop {
            header_line.clear();
            let n = sse_reader.read_line(&mut header_line).await.unwrap();
            if n == 0 || header_line == "\r\n" || header_line == "\n" {
                break;
            }
        }

        let mut endpoint_path = String::new();
        for _ in 0..10 {
            let mut line = String::new();
            sse_reader.read_line(&mut line).await.unwrap();
            if let Some(rest) = line.strip_prefix("data:") {
                endpoint_path = rest.trim().to_string();
                break;
            }
        }
        assert!(
            endpoint_path.starts_with("/messages/?session_id="),
            "endpoint SSE tidak valid: {endpoint_path}"
        );

        // 2. Kirim initialize & tools/list via session_id
        let (status, _) = send_http_post(
            addr,
            &endpoint_path,
            &json!({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
        )
        .await;
        assert_eq!(status, 202);

        let (notif_status, _) = send_http_post(
            addr,
            &endpoint_path,
            &json!({"jsonrpc": "2.0", "method": "notifications/initialized"}),
        )
        .await;
        assert_eq!(notif_status, 202);

        let (list_status, _) = send_http_post(
            addr,
            &endpoint_path,
            &json!({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}),
        )
        .await;
        assert_eq!(list_status, 202);

        // 3. Baca 2 event `message` (id=1 dan id=2) dari stream SSE
        let mut messages = Vec::new();
        for _ in 0..30 {
            let mut line = String::new();
            sse_reader.read_line(&mut line).await.unwrap();
            if let Some(rest) = line.strip_prefix("data:") {
                let parsed: Value = serde_json::from_str(rest.trim()).unwrap();
                messages.push(parsed);
                if messages.len() == 2 {
                    break;
                }
            }
        }
        assert_eq!(messages.len(), 2);
        assert_eq!(messages[0]["id"], 1);
        assert_eq!(messages[0]["result"]["protocolVersion"], "2024-11-05");
        assert_eq!(messages[1]["id"], 2);
        assert!(messages[1]["result"]["tools"].as_array().is_some_and(|a| !a.is_empty()));

        // 4. Session tidak dikenal → 404; POST langsung tanpa session_id → 200
        let (not_found_status, _) = send_http_post(
            addr,
            "/messages/?session_id=tidak-ada",
            &json!({"jsonrpc": "2.0", "id": 3, "method": "ping"}),
        )
        .await;
        assert_eq!(not_found_status, 404);

        let (direct_status, direct_body) = send_http_post(
            addr,
            "/messages/",
            &json!({"jsonrpc": "2.0", "id": 4, "method": "ping"}),
        )
        .await;
        assert_eq!(direct_status, 200);
        let direct_json: Value = serde_json::from_str(&direct_body).unwrap();
        assert_eq!(direct_json["id"], 4);
    }
}
