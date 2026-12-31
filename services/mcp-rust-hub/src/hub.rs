//! Hub MCP: membungkus satu modul domain dengan kontrak `rmcp` (stdio) yang juga
//! dipakai transport HTTP/axum untuk dual-run dengan server Python.

use std::collections::HashMap;
use std::sync::{Arc, Mutex};

use rmcp::ServerHandler;
use rmcp::model::{
    CallToolRequestParams, CallToolResponse, CallToolResult, ContentBlock, ErrorData as McpError,
    Implementation, JsonObject, ListToolsResult, PaginatedRequestParams, ServerCapabilities,
    ServerConfig, Tool,
};
use rmcp::service::{RequestContext, RoleServer};
use serde_json::{Map, Value, json};

use crate::modules::Module;
use crate::modules::bridge::tools as bridge_tools;
use crate::modules::core::tools as core_tools;
use crate::modules::document::tools as document_tools;
use crate::modules::fs::tools as fs_tools;
use crate::modules::knowledge::tools as knowledge_tools;
use crate::modules::legal::tools as legal_tools;
use crate::modules::memory::tools as memory_tools;
use crate::modules::office::tools as office_tools;
use crate::modules::orchestrator::tools as orchestrator_tools;
use crate::modules::skills::tools as skills_tools;
use crate::modules::ula::tools as ula_tools;
use crate::outcome::ToolOutcome;

#[derive(Clone, Debug, Default)]
pub struct ToolStats {
    pub executions: u64,
    pub errors: u64,
}

impl ToolStats {
    pub fn to_json(&self, name: &str) -> Value {
        let success_rate = if self.executions > 0 {
            (self.executions - self.errors) as f64 / self.executions as f64
        } else {
            0.0
        };
        json!({
            "name": name,
            "executions": self.executions,
            "errors": self.errors,
            "success_rate": success_rate,
        })
    }
}

#[derive(Clone)]
pub struct Hub {
    module: Module,
    tools: Arc<Vec<Tool>>,
    tool_defs: Arc<Vec<Value>>,
    counters: Arc<Mutex<HashMap<String, ToolStats>>>,
}

impl Hub {
    pub fn new(module: Module) -> Result<Self, String> {
        module.init()?;
        let defs = module.list_tools()?;
        let mut tools = Vec::with_capacity(defs.len());
        for def in &defs {
            tools.push(tool_from_baseline(def)?);
        }
        Ok(Self {
            module,
            tools: Arc::new(tools),
            tool_defs: Arc::new(defs),
            counters: Arc::new(Mutex::new(HashMap::new())),
        })
    }

    pub fn module(&self) -> Module {
        self.module
    }

    pub fn tool_defs(&self) -> &[Value] {
        &self.tool_defs
    }

    pub fn tool_names(&self) -> Vec<String> {
        self.tool_defs
            .iter()
            .filter_map(|tool| tool.get("name").and_then(Value::as_str).map(str::to_string))
            .collect()
    }

    /// Definisi `/tools` kompatibel `ToolDefinition.to_dict()` Python.
    pub fn http_tool_definitions(&self) -> Vec<Value> {
        self.tool_defs
            .iter()
            .map(|tool| http_tool_definition(tool, self.module))
            .collect()
    }

    /// Definisi `tools/list` standar MCP (`name`, `description`, `inputSchema`).
    pub fn mcp_tool_definitions(&self) -> Vec<Value> {
        self.tools
            .iter()
            .map(|tool| {
                json!({
                    "name": tool.name,
                    "description": tool.description.as_deref().unwrap_or(""),
                    "inputSchema": Value::Object((*tool.input_schema).clone()),
                })
            })
            .collect()
    }

    pub fn record(&self, name: &str, outcome: &ToolOutcome) {
        let mut counters = self
            .counters
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner());
        let entry = counters.entry(name.to_string()).or_default();
        entry.executions += 1;
        if !outcome.success {
            entry.errors += 1;
        }
    }

    pub fn stats_for(&self, name: &str) -> ToolStats {
        self.counters
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner())
            .get(name)
            .cloned()
            .unwrap_or_default()
    }

    fn validate_arguments(&self, name: &str, arguments: &Value) -> Option<String> {
        let tool = self.tools.iter().find(|tool| tool.name == name)?;
        let schema = &*tool.input_schema;
        let mut issues = Vec::new();
        collect_validation_issues(arguments, schema, &mut Vec::new(), &mut issues);
        // Paritas `jsonschema.validate` (`best_match`): error dengan path
        // terdangkal menang, lalu path terbesar; bila seri, yang pertama.
        let mut best: Option<&ValidationIssue> = None;
        for issue in &issues {
            if best.is_none_or(|current| issue_is_better(issue, current)) {
                best = Some(issue);
            }
        }
        best.map(|issue| issue.message.clone())
    }

    pub fn registry_info(&self) -> Value {
        let mut tools_map = Map::new();
        for name in self.tool_names() {
            let stats = self.stats_for(&name);
            tools_map.insert(name.clone(), stats.to_json(&name));
        }
        json!({
            "registered_tools": self.tools.len(),
            "tool_names": self.tool_names(),
            "tools": tools_map,
        })
    }

    /// Eksekusi tool di thread blocking (SQLite/file I/O) dan catat statistik.
    pub async fn execute(&self, name: &str, arguments: Value) -> ToolOutcome {
        let module = self.module;
        let tool_name = name.to_string();
        let args = arguments;
        let outcome = tokio::task::spawn_blocking(move || module.call_tool(&tool_name, &args))
            .await
            .unwrap_or_else(|err| {
                ToolOutcome::failure(format!("tool task join error: {err}"), "TOOL_EXCEPTION")
            });
        self.record(name, &outcome);
        outcome
    }
}

fn py_repr(value: &Value) -> String {
    match value {
        Value::Null => "None".to_string(),
        Value::Bool(flag) => {
            if *flag {
                "True".to_string()
            } else {
                "False".to_string()
            }
        }
        Value::Number(number) => number.to_string(),
        Value::String(text) => format!("'{}'", text.replace('\\', "\\\\").replace('\'', "\\'")),
        Value::Array(items) => format!(
            "[{}]",
            items.iter().map(py_repr).collect::<Vec<_>>().join(", ")
        ),
        Value::Object(map) => format!(
            "{{{}}}",
            map.iter()
                .map(|(key, value)| format!("'{}': {}", key, py_repr(value)))
                .collect::<Vec<_>>()
                .join(", ")
        ),
    }
}

struct ValidationIssue {
    message: String,
    path: Vec<PathSegment>,
}

#[derive(Clone, PartialEq, Eq, PartialOrd, Ord)]
enum PathSegment {
    Index(usize),
    Key(String),
}

fn issue_is_better(candidate: &ValidationIssue, current: &ValidationIssue) -> bool {
    match candidate.path.len().cmp(&current.path.len()) {
        std::cmp::Ordering::Less => true,
        std::cmp::Ordering::Greater => false,
        std::cmp::Ordering::Equal => candidate.path > current.path,
    }
}

fn type_matches(value: &Value, expected: &str) -> bool {
    match expected {
        "string" => value.is_string(),
        "integer" => value.as_i64().is_some() || value.as_u64().is_some(),
        "number" => value.is_number(),
        "boolean" => value.is_boolean(),
        "array" => value.is_array(),
        "object" => value.is_object(),
        "null" => value.is_null(),
        _ => true,
    }
}

fn collect_validation_issues(
    value: &Value,
    schema: &Map<String, Value>,
    path: &mut Vec<PathSegment>,
    issues: &mut Vec<ValidationIssue>,
) {
    if let Some(expected) = schema.get("type").and_then(Value::as_str)
        && !type_matches(value, expected)
    {
        issues.push(ValidationIssue {
            message: format!("{} is not of type '{}'", py_repr(value), expected),
            path: path.clone(),
        });
    }
    if let Some(properties) = schema.get("properties").and_then(Value::as_object)
        && let Some(object) = value.as_object()
    {
        for (key, property_schema) in properties {
            if let Some(property_value) = object.get(key)
                && let Some(property_schema) = property_schema.as_object()
            {
                path.push(PathSegment::Key(key.clone()));
                collect_validation_issues(property_value, property_schema, path, issues);
                path.pop();
            }
        }
    }
    if let Some(required) = schema.get("required").and_then(Value::as_array)
        && let Some(object) = value.as_object()
    {
        for field in required {
            if let Some(field) = field.as_str()
                && !object.contains_key(field)
            {
                issues.push(ValidationIssue {
                    message: format!("'{field}' is a required property"),
                    path: path.clone(),
                });
            }
        }
    }
    if let Some(items_schema) = schema.get("items").and_then(Value::as_object)
        && let Some(items) = value.as_array()
    {
        for (index, item) in items.iter().enumerate() {
            path.push(PathSegment::Index(index));
            collect_validation_issues(item, items_schema, path, issues);
            path.pop();
        }
    }
}

fn tool_from_baseline(def: &Value) -> Result<Tool, String> {
    let name = def
        .get("name")
        .and_then(Value::as_str)
        .ok_or_else(|| "tool baseline tanpa name".to_string())?;
    let description = def
        .get("description")
        .and_then(Value::as_str)
        .unwrap_or("")
        .to_string();
    let schema = def
        .get("inputSchema")
        .and_then(Value::as_object)
        .cloned()
        .ok_or_else(|| format!("tool '{name}' baseline tanpa inputSchema"))?;
    let schema: JsonObject = schema;
    Ok(Tool::new_with_raw(
        name.to_string(),
        Some(description.into()),
        schema,
    ))
}

fn http_tool_definition(tool: &Value, module: Module) -> Value {
    let name = tool.get("name").and_then(Value::as_str).unwrap_or("");
    let description = tool
        .get("description")
        .and_then(Value::as_str)
        .unwrap_or("");
    let schema = tool
        .get("inputSchema")
        .cloned()
        .unwrap_or_else(|| json!({}));
    let required: Vec<String> = schema
        .get("required")
        .and_then(Value::as_array)
        .map(|items| {
            items
                .iter()
                .filter_map(|item| item.as_str().map(str::to_string))
                .collect()
        })
        .unwrap_or_default();
    let mut parameters = Vec::new();
    if let Some(properties) = schema.get("properties").and_then(Value::as_object) {
        for (param_name, param_schema) in properties {
            let mut param = Map::new();
            param.insert("name".into(), json!(param_name));
            param.insert(
                "type".into(),
                param_schema
                    .get("type")
                    .cloned()
                    .unwrap_or_else(|| json!("string")),
            );
            param.insert(
                "description".into(),
                param_schema
                    .get("description")
                    .cloned()
                    .unwrap_or_else(|| json!("")),
            );
            param.insert(
                "required".into(),
                json!(required.iter().any(|item| item == param_name)),
            );
            param.insert(
                "default".into(),
                param_schema.get("default").cloned().unwrap_or(Value::Null),
            );
            if let Some(items) = param_schema.get("items") {
                param.insert("items".into(), items.clone());
            }
            parameters.push(Value::Object(param));
        }
    }
    let returns = match module {
        Module::Bridge => bridge_tools::returns_text(name),
        Module::Skills => skills_tools::returns_text(name),
        Module::Knowledge => knowledge_tools::returns_text(name),
        Module::Memory => memory_tools::returns_text(name),
        Module::Orchestrator => orchestrator_tools::returns_text(name),
        Module::Fs => fs_tools::returns_text(name),
        Module::Document => document_tools::returns_text(name),
        Module::Core => core_tools::returns_text(name),
        Module::Legal => legal_tools::returns_text(name),
        Module::Ula => ula_tools::returns_text(name),
        Module::Office => office_tools::returns_text(name),
    };
    json!({
        "name": name,
        "description": description,
        "parameters": parameters,
        "returns": returns,
        "examples": [],
        "idempotent": false,
    })
}

impl ServerHandler for Hub {
    fn get_info(&self) -> ServerConfig {
        ServerConfig::new(ServerCapabilities::builder().enable_tools().build())
            .with_server_info(Implementation::new(
                self.module.server_info_name(),
                env!("CARGO_PKG_VERSION"),
            ))
            .with_instructions(self.module.instructions())
    }

    async fn list_tools(
        &self,
        _request: Option<PaginatedRequestParams>,
        _context: RequestContext<RoleServer>,
    ) -> Result<ListToolsResult, McpError> {
        Ok(ListToolsResult {
            tools: (*self.tools).clone(),
            ..Default::default()
        })
    }

    async fn call_tool(
        &self,
        request: CallToolRequestParams,
        _context: RequestContext<RoleServer>,
    ) -> Result<CallToolResponse, McpError> {
        let name = request.name.to_string();
        let arguments = match request.arguments {
            Some(map) => Value::Object(map),
            None => Value::Object(Map::new()),
        };
        if let Some(message) = self.validate_arguments(&name, &arguments) {
            // Paritas dengan validasi input schema server MCP Python
            // (`Input validation error: <jsonschema message>`).
            let result = CallToolResult::error(vec![ContentBlock::text(format!(
                "Input validation error: {message}"
            ))]);
            return Ok(result.into());
        }
        let outcome = self.execute(&name, arguments).await;
        let result = if outcome.success {
            let data = outcome.data.unwrap_or(Value::Null);
            let text = serde_json::to_string_pretty(&data).unwrap_or_else(|_| data.to_string());
            CallToolResult::success(vec![ContentBlock::text(text)])
        } else {
            let error = outcome
                .error
                .unwrap_or_else(|| "Tool execution failed".to_string());
            CallToolResult::error(vec![ContentBlock::text(format!(
                "Error executing tool '{name}': {error}"
            ))])
        };
        Ok(result.into())
    }
}
