//! Definisi & handler 12 tool `memory` (kontrak dari `baselines/memory.json`).

use serde_json::{Map, Value, json};

use crate::modules::memory::{db, pg};
use crate::outcome::ToolOutcome;

const MEMORY_BASELINE: &str = include_str!("../../../../../servers/tests/baselines/memory.json");

pub fn list_tools() -> Result<Vec<Value>, String> {
    let document: Value = serde_json::from_str(MEMORY_BASELINE).map_err(|err| err.to_string())?;
    document
        .get("tools")
        .and_then(Value::as_array)
        .cloned()
        .ok_or_else(|| "baseline memory tidak memuat tools".to_string())
}

pub fn returns_text(name: &str) -> &'static str {
    match name {
        "db_describe_table" => "Column names, PostgreSQL types and nullability.",
        "db_list_tables" => "Names of accessible public tables.",
        "db_select" => "Selected rows from a read-only PostgreSQL transaction.",
        "ltm_save" => "Inserted memory ID and namespace.",
        "ltm_search" => "Namespace-scoped LTM matches ranked by pgvector distance.",
        "ltm_stats" => "Memory count, average importance, last update and counts by memory type.",
        "memory_delete" => "Dict with success status and deleted key",
        "memory_evaluate" => "Dict with success status and new validation status",
        "memory_list" => "Dict with memories array, total count, limit, offset",
        "memory_quantize" => "Dict with success status and quantization info",
        "memory_save" => "Dict with success status, memory ID, and action",
        "memory_search" => "Dict with results array, total count, limit, offset",
        _ => "",
    }
}

fn string_arg(map: &Map<String, Value>, key: &str) -> Option<String> {
    match map.get(key) {
        Some(Value::String(text)) => Some(text.clone()),
        Some(Value::Number(number)) => Some(number.to_string()),
        Some(Value::Bool(flag)) => Some(flag.to_string()),
        _ => None,
    }
}

fn non_empty_arg(map: &Map<String, Value>, key: &str) -> Option<String> {
    string_arg(map, key).filter(|text| !text.is_empty())
}

fn optional_string(map: &Map<String, Value>, key: &str) -> Option<String> {
    match map.get(key) {
        None | Some(Value::Null) => None,
        Some(Value::String(text)) => Some(text.clone()),
        Some(other) => Some(other.to_string()),
    }
}

fn parse_int(value: &Value) -> Option<i64> {
    match value {
        Value::Number(number) => number
            .as_i64()
            .or_else(|| number.as_f64().map(|f| f as i64)),
        Value::String(text) => text.trim().parse::<i64>().ok(),
        Value::Bool(flag) => Some(i64::from(*flag)),
        _ => None,
    }
}

fn int_arg_default(map: &Map<String, Value>, key: &str, default: i64) -> Result<i64, ToolOutcome> {
    match map.get(key) {
        None => Ok(default),
        Some(value) if value.is_null() => Err(ToolOutcome::failure(
            format!("invalid value for {key}: null"),
            "TOOL_EXCEPTION",
        )),
        Some(value) => parse_int(value).ok_or_else(|| {
            ToolOutcome::failure(
                format!("invalid literal for int() with base 10: '{value}'"),
                "TOOL_EXCEPTION",
            )
        }),
    }
}

fn memory_result(outcome: Result<Value, String>) -> ToolOutcome {
    match outcome {
        Ok(value) => ToolOutcome::success(value),
        Err(error) => ToolOutcome::failure(error, "TOOL_EXCEPTION"),
    }
}

fn pg_result(outcome: Result<Value, pg::PgError>) -> ToolOutcome {
    match outcome {
        Ok(value) => ToolOutcome::success(value),
        Err(error) => ToolOutcome::failure(error.formatted(), "POSTGRES_ERROR"),
    }
}

fn dispatch_inner(name: &str, map: &Map<String, Value>) -> Result<ToolOutcome, ToolOutcome> {
    match name {
        "memory_save" => {
            let key = non_empty_arg(map, "key");
            let content = non_empty_arg(map, "content");
            let namespace = non_empty_arg(map, "namespace");
            let (Some(key), Some(content), Some(namespace)) = (key, content, namespace) else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameters: key, content, namespace",
                    "MISSING_PARAMETERS",
                ));
            };
            let importance = int_arg_default(map, "importance", 5)?;
            let category = map
                .get("category")
                .and_then(Value::as_str)
                .unwrap_or("general")
                .to_string();
            let memory_type = map
                .get("memory_type")
                .and_then(Value::as_str)
                .unwrap_or("semantic")
                .to_string();
            let validation_status = map
                .get("validation_status")
                .and_then(Value::as_str)
                .unwrap_or("pending")
                .to_string();
            let metadata = map.get("metadata").cloned().unwrap_or(Value::Null);
            let tags = map.get("tags").cloned().unwrap_or_else(|| json!([]));
            let summary = optional_string(map, "summary");
            let source_task_id = optional_string(map, "source_task_id");
            let project = optional_string(map, "project");
            let source = optional_string(map, "source");
            let expires_at = optional_string(map, "expires_at");
            let principal = optional_string(map, "principal");
            let embedding = match map.get("embedding") {
                None | Some(Value::Null) => None,
                Some(value) => Some(value),
            };
            let result = db::save_memory(db::SaveInput {
                key: &key,
                content: &content,
                namespace: &namespace,
                metadata: &metadata,
                category: &category,
                memory_type: &memory_type,
                validation_status: &validation_status,
                source_task_id: source_task_id.as_deref(),
                tags: &tags,
                importance,
                summary: summary.as_deref(),
                project: project.as_deref(),
                source: source.as_deref(),
                expires_at: expires_at.as_deref(),
                embedding,
                principal: principal.as_deref(),
            });
            Ok(memory_result(result))
        }
        "memory_search" => {
            let query = non_empty_arg(map, "query");
            let namespace = non_empty_arg(map, "namespace");
            let (Some(query), Some(namespace)) = (query, namespace) else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameters: query, namespace",
                    "MISSING_PARAMETERS",
                ));
            };
            let strategy = map
                .get("strategy")
                .and_then(Value::as_str)
                .unwrap_or("keyword");
            if strategy != "keyword" {
                return Ok(ToolOutcome::failure(
                    "Only keyword search is supported by the MemForge v2 adapter",
                    "UNSUPPORTED_STRATEGY",
                ));
            }
            let limit = int_arg_default(map, "limit", 10)?;
            let offset = int_arg_default(map, "offset", 0)?;
            let min_importance = int_arg_default(map, "min_importance", 1)?;
            let category = optional_string(map, "category");
            let principal = optional_string(map, "principal");
            let result = db::search_memories(
                &query,
                &namespace,
                limit,
                offset,
                category.as_deref(),
                min_importance,
                principal.as_deref(),
            );
            Ok(memory_result(result))
        }
        "memory_list" => {
            let namespace = non_empty_arg(map, "namespace");
            let Some(namespace) = namespace else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: namespace",
                    "MISSING_PARAMETERS",
                ));
            };
            let limit = int_arg_default(map, "limit", 10)?;
            let offset = int_arg_default(map, "offset", 0)?;
            let category = optional_string(map, "category");
            let principal = optional_string(map, "principal");
            let result = db::list_memories(
                &namespace,
                limit,
                offset,
                category.as_deref(),
                principal.as_deref(),
            );
            Ok(memory_result(result))
        }
        "memory_delete" => {
            let key = non_empty_arg(map, "key");
            let namespace = non_empty_arg(map, "namespace");
            let (Some(key), Some(namespace)) = (key, namespace) else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameters: key, namespace",
                    "MISSING_PARAMETERS",
                ));
            };
            let principal = optional_string(map, "principal");
            let result = match db::delete_memory(&key, &namespace, principal.as_deref()) {
                Ok(value) => value,
                Err(error) => return Ok(ToolOutcome::failure(error, "TOOL_EXCEPTION")),
            };
            if result.get("success") == Some(&Value::Bool(true)) {
                Ok(ToolOutcome::success(result))
            } else {
                let error = result
                    .get("error")
                    .and_then(Value::as_str)
                    .unwrap_or("Error")
                    .to_string();
                Ok(ToolOutcome::failure(error, "MEMORY_DELETE_ERROR"))
            }
        }
        "memory_quantize" => {
            let memory_id = non_empty_arg(map, "memory_id");
            let namespace = non_empty_arg(map, "namespace");
            let (Some(memory_id), Some(namespace)) = (memory_id, namespace) else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameters: memory_id, namespace",
                    "MISSING_PARAMETERS",
                ));
            };
            let level = map
                .get("level")
                .and_then(Value::as_str)
                .unwrap_or("summary");
            if !matches!(level, "summary" | "compressed") {
                return Ok(ToolOutcome::failure(
                    "Invalid level. Must be 'summary' or 'compressed'",
                    "INVALID_PARAMETER",
                ));
            }
            let principal = optional_string(map, "principal");
            let result =
                match db::quantize_memory(&memory_id, &namespace, level, principal.as_deref()) {
                    Ok(value) => value,
                    Err(error) => return Ok(ToolOutcome::failure(error, "TOOL_EXCEPTION")),
                };
            if result.get("success") == Some(&Value::Bool(true)) {
                Ok(ToolOutcome::success(result))
            } else {
                let error = result
                    .get("error")
                    .and_then(Value::as_str)
                    .unwrap_or("Error")
                    .to_string();
                Ok(ToolOutcome::failure(error, "MEMORY_QUANTIZE_ERROR"))
            }
        }
        "memory_evaluate" => {
            let memory_id = non_empty_arg(map, "memory_id");
            let namespace = non_empty_arg(map, "namespace");
            let status = non_empty_arg(map, "status");
            let (Some(memory_id), Some(namespace), Some(status)) = (memory_id, namespace, status)
            else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameters: memory_id, namespace, status",
                    "MISSING_PARAMETERS",
                ));
            };
            let principal = optional_string(map, "principal");
            let result =
                match db::evaluate_memory(&memory_id, &namespace, &status, principal.as_deref()) {
                    Ok(value) => value,
                    Err(error) => return Ok(ToolOutcome::failure(error, "TOOL_EXCEPTION")),
                };
            if result.get("success") == Some(&Value::Bool(true)) {
                Ok(ToolOutcome::success(result))
            } else {
                let error = result
                    .get("error")
                    .and_then(Value::as_str)
                    .unwrap_or("Error")
                    .to_string();
                Ok(ToolOutcome::failure(error, "MEMORY_EVALUATE_ERROR"))
            }
        }
        "db_list_tables" => Ok(pg_result(pg::list_tables())),
        "db_describe_table" => {
            let Some(Value::String(table)) = map.get("table") else {
                return Ok(ToolOutcome::failure(
                    "table must be a string.",
                    "INVALID_TABLE",
                ));
            };
            Ok(pg_result(pg::describe_table(table)))
        }
        "db_select" => {
            let table = map.get("table");
            let columns = map.get("columns");
            let (Some(Value::String(table)), Some(Value::Array(columns))) = (table, columns) else {
                return Ok(ToolOutcome::failure(
                    "table and columns are required.",
                    "INVALID_QUERY",
                ));
            };
            if columns
                .iter()
                .any(|column| !column.is_string() || column == "*")
            {
                return Ok(ToolOutcome::failure(
                    "Specify column names; wildcard is not allowed.",
                    "INVALID_COLUMNS",
                ));
            }
            let filters = match map.get("filters") {
                None => Map::new(),
                Some(Value::Object(object)) => object.clone(),
                Some(_) => {
                    return Ok(ToolOutcome::failure(
                        "filters must be a JSON object.",
                        "INVALID_FILTERS",
                    ));
                }
            };
            let limit = match map.get("limit") {
                None => 20,
                Some(Value::Number(number)) => match number.as_i64() {
                    Some(value) => value,
                    None => {
                        return Ok(ToolOutcome::failure(
                            "limit must be an integer from 1 to 50.",
                            "INVALID_LIMIT",
                        ));
                    }
                },
                Some(_) => {
                    return Ok(ToolOutcome::failure(
                        "limit must be an integer from 1 to 50.",
                        "INVALID_LIMIT",
                    ));
                }
            };
            if !(1..=50).contains(&limit) {
                return Ok(ToolOutcome::failure(
                    "limit must be an integer from 1 to 50.",
                    "INVALID_LIMIT",
                ));
            }
            let columns: Vec<String> = columns
                .iter()
                .map(|column| column.as_str().unwrap_or("").to_string())
                .collect();
            Ok(pg_result(pg::select_rows(table, &columns, &filters, limit)))
        }
        "ltm_search" => {
            let query = match map.get("query") {
                Some(Value::String(text)) if !text.trim().is_empty() => text.clone(),
                _ => {
                    return Ok(ToolOutcome::failure(
                        "query must be a non-empty string.",
                        "INVALID_QUERY",
                    ));
                }
            };
            if query.chars().count() > 2000 {
                return Ok(ToolOutcome::failure(
                    "query exceeds 2000 characters.",
                    "INVALID_QUERY",
                ));
            }
            let limit = match map.get("limit") {
                None => 5,
                Some(Value::Number(number)) => match number.as_i64() {
                    Some(value) if (1..=10).contains(&value) => value,
                    _ => {
                        return Ok(ToolOutcome::failure(
                            "limit must be an integer from 1 to 10.",
                            "INVALID_LIMIT",
                        ));
                    }
                },
                Some(_) => {
                    return Ok(ToolOutcome::failure(
                        "limit must be an integer from 1 to 10.",
                        "INVALID_LIMIT",
                    ));
                }
            };
            let vector = match pg::embed(&query) {
                Ok(vector) => vector,
                Err(error) => return Ok(ToolOutcome::failure(error.formatted(), "POSTGRES_ERROR")),
            };
            Ok(pg_result(pg::ltm_search(&vector, limit)))
        }
        "ltm_stats" => Ok(pg_result(pg::ltm_stats())),
        "ltm_save" => {
            let content = match map.get("content") {
                Some(Value::String(text))
                    if !text.trim().is_empty() && text.chars().count() <= 2000 =>
                {
                    text.clone()
                }
                _ => {
                    return Ok(ToolOutcome::failure(
                        "content must contain 1-2000 characters.",
                        "INVALID_CONTENT",
                    ));
                }
            };
            let importance = match map.get("importance") {
                None => 0.5,
                Some(Value::Number(number)) => match number.as_f64() {
                    Some(value) if (0.0..=1.0).contains(&value) => value,
                    _ => {
                        return Ok(ToolOutcome::failure(
                            "importance must be a number from 0.0 to 1.0.",
                            "INVALID_IMPORTANCE",
                        ));
                    }
                },
                Some(_) => {
                    return Ok(ToolOutcome::failure(
                        "importance must be a number from 0.0 to 1.0.",
                        "INVALID_IMPORTANCE",
                    ));
                }
            };
            let memory_type = match map.get("memory_type") {
                None => "semantic".to_string(),
                Some(Value::String(text)) if pg::is_valid_memory_type(text) => text.clone(),
                Some(_) => {
                    return Ok(ToolOutcome::failure(
                        "memory_type must be episodic, semantic or procedural.",
                        "INVALID_MEMORY_TYPE",
                    ));
                }
            };
            let trimmed = content.trim().to_string();
            let vector = match pg::embed(&trimmed) {
                Ok(vector) => vector,
                Err(error) => return Ok(ToolOutcome::failure(error.formatted(), "POSTGRES_ERROR")),
            };
            Ok(pg_result(pg::ltm_save(
                &trimmed,
                &vector,
                importance,
                &memory_type,
            )))
        }
        other => Ok(ToolOutcome::failure(
            format!("Tool '{other}' not found"),
            "TOOL_NOT_FOUND",
        )),
    }
}

pub fn dispatch(name: &str, arguments: &Value) -> ToolOutcome {
    let empty = Map::new();
    let map = arguments.as_object().unwrap_or(&empty);
    match dispatch_inner(name, map) {
        Ok(outcome) => outcome,
        Err(outcome) => outcome,
    }
}
