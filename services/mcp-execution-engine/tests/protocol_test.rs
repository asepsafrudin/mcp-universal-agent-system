//! Protocol-level integration tests.
//!
//! They drive `McpServer::handle_line` exactly the way the stdio transport
//! does — one JSON line in, one JSON line out — without spawning a process.

use mcp_execution_engine::protocol::handler::McpServer;
use mcp_execution_engine::sandbox::SandboxConfig;
use serde_json::{json, Value};

fn test_server() -> McpServer {
    McpServer::new(SandboxConfig::new("target/test-workspace"))
}

async fn request(server: &McpServer, payload: Value) -> Value {
    let line = serde_json::to_string(&payload).expect("request must serialize");
    let response = server
        .handle_line(&line)
        .await
        .expect("requests must always receive a response");
    serde_json::from_str(&response).expect("response must be a JSON object")
}

#[tokio::test]
async fn initialize_echoes_supported_protocol_version() {
    let response = request(
        &test_server(),
        json!({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": { "name": "integration-test", "version": "0.1.0" }
            }
        }),
    )
    .await;

    assert_eq!(response["jsonrpc"], "2.0");
    assert_eq!(response["id"], 1);
    assert_eq!(response["result"]["protocolVersion"], "2024-11-05");
    assert_eq!(
        response["result"]["serverInfo"]["name"],
        "mcp-execution-engine"
    );
    assert_eq!(
        response["result"]["capabilities"]["tools"]["listChanged"],
        false
    );
}

#[tokio::test]
async fn initialize_counters_with_latest_for_unknown_version() {
    let response = request(
        &test_server(),
        json!({
            "jsonrpc": "2.0",
            "id": "init-2",
            "method": "initialize",
            "params": {
                "protocolVersion": "1999-01-01",
                "capabilities": {},
                "clientInfo": { "name": "integration-test", "version": "0.1.0" }
            }
        }),
    )
    .await;

    assert_eq!(response["id"], "init-2");
    assert_eq!(response["result"]["protocolVersion"], "2025-06-18");
}

#[tokio::test]
async fn tools_list_advertises_the_engine_tools() {
    let response = request(
        &test_server(),
        json!({ "jsonrpc": "2.0", "id": 2, "method": "tools/list" }),
    )
    .await;

    let tools = response["result"]["tools"]
        .as_array()
        .expect("tools must be an array");
    let names: Vec<&str> = tools
        .iter()
        .filter_map(|tool| tool["name"].as_str())
        .collect();
    assert_eq!(names, vec!["execute_code", "validate_syntax"]);

    for tool in tools {
        assert!(
            tool["description"]
                .as_str()
                .is_some_and(|text| !text.is_empty()),
            "every tool needs a description"
        );
        assert_eq!(tool["inputSchema"]["type"], "object");
        assert!(tool["inputSchema"]["properties"].is_object());
        assert!(tool["inputSchema"]["required"].is_array());
    }
}

#[tokio::test]
async fn notifications_never_get_a_response() {
    let server = test_server();
    let line = r#"{"jsonrpc":"2.0","method":"notifications/initialized"}"#;
    assert!(server.handle_line(line).await.is_none());
}

#[tokio::test]
async fn malformed_json_maps_to_parse_error() {
    let server = test_server();
    let response = server
        .handle_line("{definitely not json")
        .await
        .expect("parse errors are still answered");
    let value: Value = serde_json::from_str(&response).expect("valid response JSON");

    assert_eq!(value["error"]["code"], -32700);
    assert!(value["id"].is_null());
}

#[tokio::test]
async fn unknown_method_maps_to_method_not_found() {
    let response = request(
        &test_server(),
        json!({ "jsonrpc": "2.0", "id": 3, "method": "does/not/exist" }),
    )
    .await;

    assert_eq!(response["error"]["code"], -32601);
}

#[tokio::test]
async fn unknown_tool_maps_to_invalid_params() {
    let response = request(
        &test_server(),
        json!({
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": { "name": "delete_everything", "arguments": {} }
        }),
    )
    .await;

    assert_eq!(response["error"]["code"], -32602);
}

#[tokio::test]
async fn execute_code_rejects_unknown_language() {
    let response = request(
        &test_server(),
        json!({
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "execute_code",
                "arguments": { "language": "ruby", "code": "puts 1" }
            }
        }),
    )
    .await;

    assert_eq!(response["error"]["code"], -32602);
}

#[tokio::test]
async fn ping_returns_empty_object() {
    let response = request(
        &test_server(),
        json!({ "jsonrpc": "2.0", "id": 6, "method": "ping" }),
    )
    .await;

    assert_eq!(response["result"], json!({}));
}

#[tokio::test]
async fn validate_syntax_reports_valid_snippet() {
    let response = request(
        &test_server(),
        json!({
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {
                "name": "validate_syntax",
                "arguments": {
                    "language": "typescript",
                    "code": "const x: number = 42;"
                }
            }
        }),
    )
    .await;

    let text = response["result"]["content"][0]["text"]
        .as_str()
        .expect("result must contain JSON text");
    let payload: Value = serde_json::from_str(text).expect("payload must be valid JSON");
    assert_eq!(payload["valid"], true);
    assert_eq!(payload["issues"], json!([]));
}

#[tokio::test]
async fn validate_syntax_reports_structured_issues_for_broken_code() {
    let response = request(
        &test_server(),
        json!({
            "jsonrpc": "2.0",
            "id": 8,
            "method": "tools/call",
            "params": {
                "name": "validate_syntax",
                "arguments": {
                    "language": "python",
                    "code": "def broken(:\n    pass"
                }
            }
        }),
    )
    .await;

    let text = response["result"]["content"][0]["text"]
        .as_str()
        .expect("result must contain JSON text");
    let payload: Value = serde_json::from_str(text).expect("payload must be valid JSON");
    assert_eq!(payload["valid"], false);
    let issues = payload["issues"]
        .as_array()
        .expect("issues must be an array");
    assert!(!issues.is_empty());
    assert!(issues[0]["row"].is_u64());
    assert!(issues[0]["column"].is_u64());
    assert!(issues[0]["message"].is_string());
}
