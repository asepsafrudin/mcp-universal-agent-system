//! MCP domain types: initialization handshake, tool schemas and tool results.
//!
//! Supported protocol revisions: `2024-11-05`, `2025-03-26`, `2025-06-18`.
//! Negotiation follows the MCP rule: if the client asks for a revision we
//! speak, echo it back; otherwise counter with our latest revision and let the
//! client decide whether to continue.

use serde::{Deserialize, Serialize};
use serde_json::{json, Value};

/// The newest MCP revision this server implements.
pub const LATEST_PROTOCOL_VERSION: &str = "2025-06-18";

/// Revisions the server is able to speak.
pub const SUPPORTED_PROTOCOL_VERSIONS: &[&str] = &["2024-11-05", "2025-03-26", "2025-06-18"];

/// Pick the protocol version for the session (see module docs).
pub fn negotiate_protocol_version(requested: &str) -> String {
    if SUPPORTED_PROTOCOL_VERSIONS.contains(&requested) {
        requested.to_string()
    } else {
        LATEST_PROTOCOL_VERSION.to_string()
    }
}

// ---------------------------------------------------------------------------
// initialize
// ---------------------------------------------------------------------------

#[derive(Debug, Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct InitializeParams {
    pub protocol_version: String,
    #[serde(default)]
    pub capabilities: Value,
    #[serde(default)]
    pub client_info: Option<ClientInfo>,
}

#[derive(Debug, Clone, Deserialize)]
pub struct ClientInfo {
    pub name: String,
    pub version: String,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct InitializeResult {
    pub protocol_version: String,
    pub capabilities: ServerCapabilities,
    pub server_info: ServerInfo,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub instructions: Option<String>,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ServerCapabilities {
    pub tools: ToolsCapability,
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ToolsCapability {
    /// `false`: the tool set is static, `notifications/tools/list_changed`
    /// will never be emitted.
    pub list_changed: bool,
}

#[derive(Debug, Serialize)]
pub struct ServerInfo {
    pub name: String,
    pub version: String,
}

// ---------------------------------------------------------------------------
// tools/list
// ---------------------------------------------------------------------------

#[derive(Debug, Serialize)]
pub struct ToolsListResult {
    pub tools: Vec<Tool>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Tool {
    pub name: String,
    pub description: String,
    /// JSON Schema for the `arguments` object of `tools/call`.
    pub input_schema: Value,
}

// ---------------------------------------------------------------------------
// tools/call
// ---------------------------------------------------------------------------

#[derive(Debug, Deserialize)]
pub struct CallToolParams {
    pub name: String,
    #[serde(default)]
    pub arguments: Option<Value>,
}

/// The result of `tools/call`. Tool *execution* failures are reported here
/// with `isError: true` — only protocol-level problems (unknown tool, malformed
/// arguments) become JSON-RPC errors (MCP specification rule).
#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct CallToolResult {
    pub content: Vec<ContentBlock>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub is_error: Option<bool>,
}

#[derive(Debug, Clone, Serialize)]
#[serde(tag = "type", rename_all = "snake_case")]
pub enum ContentBlock {
    Text { text: String },
}

impl CallToolResult {
    /// A successful result containing one text block.
    pub fn text(text: impl Into<String>) -> Self {
        Self {
            content: vec![ContentBlock::Text { text: text.into() }],
            is_error: None,
        }
    }

    /// A tool execution failure (visible to the agent as `isError: true`).
    pub fn error(message: impl Into<String>) -> Self {
        Self {
            content: vec![ContentBlock::Text {
                text: message.into(),
            }],
            is_error: Some(true),
        }
    }

    /// A successful result whose text block is the pretty-printed JSON of
    /// `value` — the machine-readable payload agents can parse directly.
    pub fn json<T: Serialize + ?Sized>(value: &T) -> Result<Self, serde_json::Error> {
        Ok(Self::text(serde_json::to_string_pretty(value)?))
    }
}

// ---------------------------------------------------------------------------
// Tool catalogue
// ---------------------------------------------------------------------------

/// The static tool catalogue advertised through `tools/list`.
pub fn tool_definitions() -> Vec<Tool> {
    vec![execute_code_tool(), validate_syntax_tool()]
}

fn execute_code_tool() -> Tool {
    Tool {
        name: "execute_code".to_string(),
        description: "Execute a self-contained JavaScript, TypeScript or Python program inside \
                      an isolated temporary workspace and return structured results: exit code, \
                      stdout, stderr, duration and a timeout flag. Each run gets a hard \
                      wall-clock timeout and its files are deleted afterwards."
            .to_string(),
        input_schema: json!({
            "type": "object",
            "properties": {
                "language": {
                    "type": "string",
                    "enum": ["javascript", "typescript", "python"],
                    "description": "Language of the snippet."
                },
                "code": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Complete, self-contained program to execute."
                },
                "timeout_secs": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 60,
                    "default": 10,
                    "description": "Wall-clock limit; runs that exceed it are killed."
                },
                "stdin": {
                    "type": "string",
                    "description": "Optional text piped to the process's standard input."
                }
            },
            "required": ["language", "code"],
            "additionalProperties": false
        }),
    }
}

fn validate_syntax_tool() -> Tool {
    Tool {
        name: "validate_syntax".to_string(),
        description:
            "Parse a JavaScript, TypeScript or Python snippet with tree-sitter and report \
                      whether it is syntactically valid, without executing it. Returns \
                      `{ \"valid\": bool, \"issues\": [...] }` where each issue carries a 0-based \
                      row/column position. Use it to reject broken code before calling \
                      `execute_code`."
                .to_string(),
        input_schema: json!({
            "type": "object",
            "properties": {
                "language": {
                    "type": "string",
                    "enum": ["javascript", "typescript", "python"],
                    "description": "Language of the snippet."
                },
                "code": {
                    "type": "string",
                    "minLength": 1,
                    "description": "Source code to validate."
                }
            },
            "required": ["language", "code"],
            "additionalProperties": false
        }),
    }
}
