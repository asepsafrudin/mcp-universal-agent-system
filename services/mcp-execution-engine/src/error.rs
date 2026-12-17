//! Crate-wide error type and its mapping onto JSON-RPC 2.0 error codes.
//!
//! MCP reuses the JSON-RPC 2.0 error model:
//! - `-32700` parse error      (invalid JSON, id unknown → `id: null`)
//! - `-32600` invalid request  (valid JSON, invalid envelope)
//! - `-32601` method not found
//! - `-32602` invalid params   (including "unknown tool")
//! - `-32603` internal error
//! - `-32000..=-32099` application-defined server errors (we use `-32000`
//!   for tool/execution failures that must stay at the protocol level).

use crate::protocol::jsonrpc::{self, ErrorObject};

#[derive(Debug, thiserror::Error)]
pub enum ServerError {
    #[error("parse error: {0}")]
    ParseError(String),

    #[error("invalid request: {0}")]
    InvalidRequest(String),

    #[error("method not found: {0}")]
    MethodNotFound(String),

    #[error("invalid params: {0}")]
    InvalidParams(String),

    #[error("internal error: {0}")]
    Internal(String),

    #[error("tool execution failed: {0}")]
    ToolExecution(String),
}

impl ServerError {
    /// The JSON-RPC error code that represents this condition.
    pub fn code(&self) -> i64 {
        match self {
            Self::ParseError(_) => jsonrpc::PARSE_ERROR,
            Self::InvalidRequest(_) => jsonrpc::INVALID_REQUEST,
            Self::MethodNotFound(_) => jsonrpc::METHOD_NOT_FOUND,
            Self::InvalidParams(_) => jsonrpc::INVALID_PARAMS,
            Self::Internal(_) => jsonrpc::INTERNAL_ERROR,
            Self::ToolExecution(_) => jsonrpc::TOOL_EXECUTION_ERROR,
        }
    }

    /// Consume the error into a JSON-RPC `error` object.
    pub fn into_error_object(self) -> ErrorObject {
        ErrorObject::new(self.code(), self.to_string())
    }
}
