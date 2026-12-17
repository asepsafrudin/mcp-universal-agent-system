//! The MCP protocol handler: turns one JSON-RPC message into an optional response.
//!
//! Flow per incoming line (see README for the full diagram):
//!
//! 1. JSON syntax check            → `-32700` on failure
//! 2. JSON-RPC envelope check      → `-32600` on failure
//! 3. Notification?                → handle, produce no response
//! 4. Dispatch by method:
//!    - `initialize`   → capabilities + serverInfo
//!    - `ping`         → `{}` (MCP utility method)
//!    - `tools/list`   → static tool catalogue
//!    - `tools/call`   → validate arguments, then run the tool
//!    - anything else  → `-32601`
//!
//! The handler is transport-agnostic: it takes a `&str` line and returns an
//! optional `String` line. `main.rs` owns the stdin/stdout plumbing.

use std::str::FromStr;
use std::sync::Arc;
use std::time::Duration;

use serde_json::{json, Value};
use tracing::{debug, info, warn};

use crate::error::ServerError;
use crate::protocol::jsonrpc::{self, Request, RequestId, Response};
use crate::protocol::mcp::{
    self, CallToolParams, CallToolResult, InitializeParams, InitializeResult, ServerCapabilities,
    ServerInfo, ToolsCapability, ToolsListResult,
};
use crate::sandbox::{CodeSandbox, Language, SandboxConfig};
use crate::validators;

const SERVER_NAME: &str = "mcp-execution-engine";
const SERVER_VERSION: &str = env!("CARGO_PKG_VERSION");

pub struct McpServer {
    sandbox: Arc<CodeSandbox>,
}

impl McpServer {
    pub fn new(config: SandboxConfig) -> Self {
        Self {
            sandbox: Arc::new(CodeSandbox::new(config)),
        }
    }

    /// Handle one transport line. Returns the serialized response, or `None`
    /// when the message is a notification (notifications are never answered,
    /// even when they are malformed).
    pub async fn handle_line(&self, line: &str) -> Option<String> {
        let line = line.trim();
        if line.is_empty() {
            return None;
        }

        // Layer 1 — JSON syntax.
        let value: Value = match serde_json::from_str(line) {
            Ok(value) => value,
            Err(err) => {
                warn!(error = %err, "rejected malformed JSON");
                return Some(Self::encode(Response::error(
                    None,
                    ServerError::ParseError(err.to_string()).into_error_object(),
                )));
            }
        };

        // MCP stdio carries exactly one message per line; batch arrays are not
        // part of the transport in any supported revision.
        if value.is_array() {
            return Some(Self::encode(Response::error(
                None,
                ServerError::InvalidRequest(
                    "batch requests are not supported over stdio".to_string(),
                )
                .into_error_object(),
            )));
        }

        // Layer 2 — JSON-RPC envelope.
        let request: Request = match serde_json::from_value(value.clone()) {
            Ok(request) => request,
            Err(err) => {
                let id = Self::extract_id(&value);
                return Some(Self::encode(Response::error(
                    id,
                    ServerError::InvalidRequest(err.to_string()).into_error_object(),
                )));
            }
        };

        if request.jsonrpc != jsonrpc::JSONRPC_VERSION {
            return Some(Self::encode(Response::error(
                request.id,
                ServerError::InvalidRequest(format!(
                    "unsupported jsonrpc version '{}' (expected '{}')",
                    request.jsonrpc,
                    jsonrpc::JSONRPC_VERSION
                ))
                .into_error_object(),
            )));
        }

        // Notifications never receive a response.
        let Some(id) = request.id else {
            self.handle_notification(&request.method, request.params)
                .await;
            return None;
        };

        debug!(method = %request.method, "dispatching request");
        let response = match self.dispatch(&request.method, request.params).await {
            Ok(result) => Response::success(Some(id), result),
            Err(err) => {
                warn!(method = %request.method, error = %err, "request failed");
                Response::error(Some(id), err.into_error_object())
            }
        };
        Some(Self::encode(response))
    }

    // -- dispatch ----------------------------------------------------------

    async fn dispatch(&self, method: &str, params: Option<Value>) -> Result<Value, ServerError> {
        match method {
            "initialize" => self.initialize(params),
            "ping" => Ok(json!({})),
            "tools/list" => self.tools_list(),
            "tools/call" => self.tools_call(params).await,
            other => Err(ServerError::MethodNotFound(other.to_string())),
        }
    }

    async fn handle_notification(&self, method: &str, _params: Option<Value>) {
        match method {
            "notifications/initialized" => info!("client confirmed initialization"),
            "notifications/cancelled" => debug!("client cancelled a request"),
            other => debug!(method = %other, "ignoring notification"),
        }
    }

    // -- initialize --------------------------------------------------------

    fn initialize(&self, params: Option<Value>) -> Result<Value, ServerError> {
        let params: InitializeParams = serde_json::from_value(params.unwrap_or_else(|| json!({})))
            .map_err(|err| ServerError::InvalidParams(format!("initialize: {err}")))?;

        let version = mcp::negotiate_protocol_version(&params.protocol_version);
        if let Some(client) = &params.client_info {
            info!(
                client_name = %client.name,
                client_version = %client.version,
                requested = %params.protocol_version,
                negotiated = %version,
                "client initialized"
            );
        } else {
            info!(
                requested = %params.protocol_version,
                negotiated = %version,
                "client initialized (no clientInfo provided)"
            );
        }

        let result = InitializeResult {
            protocol_version: version,
            capabilities: ServerCapabilities {
                tools: ToolsCapability {
                    list_changed: false,
                },
            },
            server_info: ServerInfo {
                name: SERVER_NAME.to_string(),
                version: SERVER_VERSION.to_string(),
            },
            instructions: Some(
                "Execution engine for JavaScript, TypeScript and Python. \
                 Call validate_syntax before execute_code; every run happens in an isolated \
                 temporary workspace with a hard wall-clock timeout."
                    .to_string(),
            ),
        };
        serde_json::to_value(result).map_err(|err| ServerError::Internal(err.to_string()))
    }

    // -- tools/list --------------------------------------------------------

    fn tools_list(&self) -> Result<Value, ServerError> {
        serde_json::to_value(ToolsListResult {
            tools: mcp::tool_definitions(),
        })
        .map_err(|err| ServerError::Internal(err.to_string()))
    }

    // -- tools/call --------------------------------------------------------

    async fn tools_call(&self, params: Option<Value>) -> Result<Value, ServerError> {
        let params: CallToolParams = serde_json::from_value(params.unwrap_or_else(|| json!({})))
            .map_err(|err| ServerError::InvalidParams(format!("tools/call: {err}")))?;

        let result = match params.name.as_str() {
            "execute_code" => self.call_execute_code(params.arguments).await?,
            "validate_syntax" => self.call_validate_syntax(params.arguments)?,
            other => {
                return Err(ServerError::InvalidParams(format!(
                    "unknown tool: '{other}'"
                )));
            }
        };

        serde_json::to_value(result).map_err(|err| ServerError::Internal(err.to_string()))
    }

    async fn call_execute_code(
        &self,
        arguments: Option<Value>,
    ) -> Result<CallToolResult, ServerError> {
        #[derive(serde::Deserialize)]
        struct Args {
            language: String,
            code: String,
            #[serde(default)]
            timeout_secs: Option<u64>,
            #[serde(default)]
            stdin: Option<String>,
        }

        let args: Args = serde_json::from_value(arguments.unwrap_or_else(|| json!({})))
            .map_err(|err| ServerError::InvalidParams(format!("execute_code: {err}")))?;

        let language = Language::from_str(&args.language)
            .map_err(|err| ServerError::InvalidParams(format!("execute_code: {err}")))?;

        let timeout = args.timeout_secs.map(Duration::from_secs);
        debug!(
            tool = "execute_code",
            language = language.as_str(),
            code_bytes = args.code.len(),
            timeout_secs = self.sandbox.config().clamp_timeout(timeout).as_secs(),
            "tool invoked"
        );

        match self
            .sandbox
            .execute(language, &args.code, args.stdin.as_deref(), timeout)
            .await
        {
            Ok(output) => {
                CallToolResult::json(&output).map_err(|err| ServerError::Internal(err.to_string()))
            }
            Err(err) => {
                // Execution-level failure: reported as a tool error so the
                // agent sees it in-band instead of as a transport failure.
                debug!(error = %err, "sandbox execution failed");
                Ok(CallToolResult::error(format!("execution failed: {err}")))
            }
        }
    }

    fn call_validate_syntax(
        &self,
        arguments: Option<Value>,
    ) -> Result<CallToolResult, ServerError> {
        #[derive(serde::Deserialize)]
        struct Args {
            language: String,
            code: String,
        }

        let args: Args = serde_json::from_value(arguments.unwrap_or_else(|| json!({})))
            .map_err(|err| ServerError::InvalidParams(format!("validate_syntax: {err}")))?;
        let language = Language::from_str(&args.language)
            .map_err(|err| ServerError::InvalidParams(format!("validate_syntax: {err}")))?;

        debug!(
            tool = "validate_syntax",
            language = language.as_str(),
            code_bytes = args.code.len(),
            "tool invoked"
        );

        match validators::validate_syntax(language, &args.code) {
            Ok(()) => CallToolResult::json(&json!({ "valid": true, "issues": [] }))
                .map_err(|err| ServerError::Internal(err.to_string())),
            Err(validators::ValidationError::Syntax { issues, .. }) => {
                CallToolResult::json(&json!({ "valid": false, "issues": issues }))
                    .map_err(|err| ServerError::Internal(err.to_string()))
            }
            Err(err) => Ok(CallToolResult::error(err.to_string())),
        }
    }

    // -- helpers -----------------------------------------------------------

    fn encode(response: Response) -> String {
        // `Response` only holds serializable data; the fallback exists so a
        // hypothetical serialization bug can never kill the transport loop.
        serde_json::to_string(&response).unwrap_or_else(|_| {
            r#"{"jsonrpc":"2.0","id":null,"error":{"code":-32603,"message":"failed to encode response"}}"#
                .to_string()
        })
    }

    /// Best-effort id extraction from a raw value, so `-32600` responses can
    /// still echo the caller's id.
    fn extract_id(value: &Value) -> Option<RequestId> {
        match value.get("id") {
            Some(Value::Number(number)) => number.as_i64().map(RequestId::Number),
            Some(Value::String(text)) => Some(RequestId::String(text.clone())),
            _ => None,
        }
    }
}
