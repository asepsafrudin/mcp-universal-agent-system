//! Minimal JSON-RPC 2.0 message types for the MCP stdio transport.
//!
//! MCP uses **newline-delimited JSON-RPC 2.0**: every line on stdin/stdout is
//! exactly one JSON message. Batch requests (JSON arrays) are not part of the
//! stdio transport in the current protocol revisions, so the handler rejects
//! them explicitly.
//!
//! A message without an `id` member is a **notification** — the peer must
//! never answer it. `Request` models both cases with `id: Option<RequestId>`.

use serde::{Deserialize, Serialize};
use serde_json::Value;

pub const JSONRPC_VERSION: &str = "2.0";

// Standard JSON-RPC 2.0 error codes.
pub const PARSE_ERROR: i64 = -32700;
pub const INVALID_REQUEST: i64 = -32600;
pub const METHOD_NOT_FOUND: i64 = -32601;
pub const INVALID_PARAMS: i64 = -32602;
pub const INTERNAL_ERROR: i64 = -32603;

// MCP server-specific error range (-32000 ..= -32099).
pub const TOOL_EXECUTION_ERROR: i64 = -32000;

/// A JSON-RPC request id: a number or a string, per the specification.
#[derive(Debug, Clone, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(untagged)]
pub enum RequestId {
    Number(i64),
    String(String),
}

impl std::fmt::Display for RequestId {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            RequestId::Number(n) => write!(f, "{n}"),
            RequestId::String(s) => write!(f, "\"{s}\""),
        }
    }
}

/// An incoming request *or* notification (`id == None`).
#[derive(Debug, Deserialize)]
pub struct Request {
    pub jsonrpc: String,

    /// `None` marks a notification: no response may be sent for it.
    #[serde(default)]
    pub id: Option<RequestId>,

    pub method: String,

    #[serde(default)]
    pub params: Option<Value>,
}

/// An outgoing response. Exactly one of `result` / `error` is present.
#[derive(Debug, Serialize)]
pub struct Response {
    pub jsonrpc: &'static str,
    /// Echoes the request id; `null` when it could not be determined
    /// (e.g. a parse error before the id was readable).
    pub id: Option<RequestId>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub result: Option<Value>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub error: Option<ErrorObject>,
}

impl Response {
    pub fn success(id: Option<RequestId>, result: Value) -> Self {
        Self {
            jsonrpc: JSONRPC_VERSION,
            id,
            result: Some(result),
            error: None,
        }
    }

    pub fn error(id: Option<RequestId>, error: ErrorObject) -> Self {
        Self {
            jsonrpc: JSONRPC_VERSION,
            id,
            result: None,
            error: Some(error),
        }
    }
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ErrorObject {
    pub code: i64,
    pub message: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub data: Option<Value>,
}

impl ErrorObject {
    pub fn new(code: i64, message: impl Into<String>) -> Self {
        Self {
            code,
            message: message.into(),
            data: None,
        }
    }
}
