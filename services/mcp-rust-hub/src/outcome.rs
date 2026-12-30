//! Uniform tool execution outcome used by both MCP stdio and HTTP transports.

use serde_json::Value;

#[derive(Clone, Debug)]
pub struct ToolOutcome {
    pub success: bool,
    pub data: Option<Value>,
    pub error: Option<String>,
    pub error_code: Option<String>,
    /// Paritas `ToolResult.context` Python (default kosong).
    pub context: Option<Value>,
}

impl ToolOutcome {
    pub fn success(data: Value) -> Self {
        Self {
            success: true,
            data: Some(data),
            error: None,
            error_code: None,
            context: None,
        }
    }

    pub fn failure(error: impl Into<String>, error_code: impl Into<String>) -> Self {
        Self {
            success: false,
            data: None,
            error: Some(error.into()),
            error_code: Some(error_code.into()),
            context: None,
        }
    }

    pub fn with_context(mut self, context: Value) -> Self {
        self.context = Some(context);
        self
    }
}

impl From<String> for ToolOutcome {
    fn from(error: String) -> Self {
        ToolOutcome::failure(error, "TOOL_EXCEPTION")
    }
}

impl From<&str> for ToolOutcome {
    fn from(error: &str) -> Self {
        ToolOutcome::failure(error, "TOOL_EXCEPTION")
    }
}
