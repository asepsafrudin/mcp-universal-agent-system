//! Definisi tool (dibaca dari baseline kontrak Python yang dibekukan) dan
//! implementasi handler tool `skills`.

use serde_json::{Map, Value, json};

use crate::modules::skills::db::{self, RegisterSkill};
use crate::modules::skills::registry_loader;
use crate::outcome::ToolOutcome;

/// Baseline kontrak MCP dibekukan di `servers/tests/baselines/skills.json`.
/// Tool list Rust wajib identik dengan snapshot ini (lihat `test_contract_stdio_matrix.py`).
const SKILLS_BASELINE: &str = include_str!("../../../../../servers/tests/baselines/skills.json");

pub fn list_tools() -> Result<Vec<Value>, String> {
    let document: Value = serde_json::from_str(SKILLS_BASELINE).map_err(|err| err.to_string())?;
    let tools = document
        .get("tools")
        .and_then(Value::as_array)
        .cloned()
        .ok_or_else(|| "baseline skills tidak memuat tools".to_string())?;
    Ok(tools)
}

pub fn returns_text(name: &str) -> &'static str {
    match name {
        "skill_delete" => "Dict with status (deleted|not_found)",
        "skill_list" => "Dict with skills array and count",
        "skill_load" => "Dict with status (loaded|not_found) and full skill object",
        "skill_load_registry" => {
            "Dict with preview/load status, change counts, errors, and stale Agent Skills"
        }
        "skill_recall" => "Dict with ranked skill metadata (name, namespace, description, score)",
        "skill_register" => "Dict with status (registered|updated), id, name, namespace",
        "skill_update" => "Dict with status (updated|not_found) ",
        _ => "",
    }
}

fn truthy(value: Option<&Value>) -> bool {
    match value {
        None | Some(Value::Null) => false,
        Some(Value::Bool(flag)) => *flag,
        Some(Value::String(text)) => !text.is_empty(),
        Some(Value::Number(number)) => number.as_f64().map(|f| f != 0.0).unwrap_or(false),
        Some(Value::Array(items)) => !items.is_empty(),
        Some(Value::Object(map)) => !map.is_empty(),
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

fn namespace_arg(map: &Map<String, Value>, default: &str) -> Result<String, ToolOutcome> {
    match map.get("namespace") {
        None => Ok(default.to_string()),
        Some(Value::String(text)) => Ok(text.clone()),
        Some(Value::Null) => Err(ToolOutcome::failure(
            "namespace wajib diisi",
            "TOOL_EXCEPTION",
        )),
        Some(other) => Ok(other.to_string()),
    }
}

fn optional_namespace(map: &Map<String, Value>) -> Option<String> {
    match map.get("namespace") {
        Some(Value::String(text)) => Some(text.clone()),
        Some(other) if !matches!(other, Value::Null) => Some(other.to_string()),
        _ => None,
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

fn limited_int(
    map: &Map<String, Value>,
    key: &str,
    default: i64,
    cap: i64,
) -> Result<i64, ToolOutcome> {
    let raw = match map.get(key) {
        None | Some(Value::Null) => return Ok(default),
        Some(value) if !truthy(Some(value)) => return Ok(default),
        Some(value) => value,
    };
    let parsed = parse_int(raw).ok_or_else(|| {
        ToolOutcome::failure(
            format!("invalid literal for int() with base 10: '{raw}'"),
            "TOOL_EXCEPTION",
        )
    })?;
    Ok(parsed.min(cap))
}

fn array_or_empty(map: &Map<String, Value>, key: &str) -> Value {
    match map.get(key) {
        Some(value) if truthy(Some(value)) => value.clone(),
        _ => json!([]),
    }
}

fn parse_version(map: &Map<String, Value>) -> Result<i64, ToolOutcome> {
    match map.get("version") {
        None | Some(Value::Null) => Ok(1),
        Some(value) => parse_int(value).ok_or_else(|| {
            ToolOutcome::failure(
                format!("invalid literal for int() with base 10: '{value}'"),
                "TOOL_EXCEPTION",
            )
        }),
    }
}

fn parse_embedding(map: &Map<String, Value>) -> Result<Option<Vec<f32>>, ToolOutcome> {
    let value = match map.get("embedding") {
        None | Some(Value::Null) => return Ok(None),
        Some(Value::Array(items)) if items.is_empty() => return Ok(None),
        Some(Value::Array(items)) => items,
        Some(_) => {
            return Err(ToolOutcome::failure(
                "embedding harus berupa array angka",
                "TOOL_EXCEPTION",
            ));
        }
    };
    let mut out = Vec::with_capacity(value.len());
    for item in value {
        let float = match item {
            Value::Number(number) => number.as_f64(),
            Value::Bool(flag) => Some(if *flag { 1.0 } else { 0.0 }),
            _ => None,
        }
        .ok_or_else(|| {
            ToolOutcome::failure("embedding harus berupa array angka", "TOOL_EXCEPTION")
        })?;
        out.push(float as f32);
    }
    Ok(Some(out))
}

fn db_connection() -> Result<rusqlite::Connection, ToolOutcome> {
    db::get_connection().map_err(|err| ToolOutcome::failure(err.to_string(), "TOOL_EXCEPTION"))
}

fn status_text(value: &Value, default: &str) -> String {
    value
        .get("status")
        .and_then(Value::as_str)
        .unwrap_or(default)
        .to_string()
}

fn dispatch_inner(name: &str, map: &Map<String, Value>) -> Result<ToolOutcome, ToolOutcome> {
    match name {
        "skill_register" => {
            let name_value = non_empty_arg(map, "name");
            let description = non_empty_arg(map, "description");
            let prompt_template = non_empty_arg(map, "prompt_template");
            let (Some(skill_name), Some(description), Some(prompt_template)) =
                (name_value, description, prompt_template)
            else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameters: name, description, prompt_template",
                    "MISSING_PARAMETERS",
                ));
            };
            let namespace = namespace_arg(map, "global")?;
            let category = map
                .get("category")
                .and_then(Value::as_str)
                .map(str::to_string)
                .unwrap_or_else(|| "general".to_string());
            let triggers = array_or_empty(map, "triggers");
            let tools_required = array_or_empty(map, "tools_required");
            let examples = array_or_empty(map, "examples");
            let version = parse_version(map)?;
            let embedding = parse_embedding(map)?;

            let conn = db_connection()?;
            let result = db::register_skill(
                &conn,
                RegisterSkill {
                    name: &skill_name,
                    description: &description,
                    prompt_template: &prompt_template,
                    namespace: &namespace,
                    category: &category,
                    triggers: &triggers,
                    tools_required: &tools_required,
                    examples: &examples,
                    version,
                    embedding,
                },
            )
            .map_err(|err| ToolOutcome::failure(err, "TOOL_EXCEPTION"))?;
            Ok(ToolOutcome::success(result))
        }
        "skill_recall" => {
            let Some(query) = non_empty_arg(map, "query") else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: query",
                    "MISSING_PARAMETERS",
                ));
            };
            let limit = limited_int(map, "limit", 5, 20)?;
            let namespace = optional_namespace(map);
            let conn = db_connection()?;
            let result = db::recall_skills(&conn, &query, namespace.as_deref(), limit)
                .map_err(|err| ToolOutcome::failure(err, "TOOL_EXCEPTION"))?;
            Ok(ToolOutcome::success(result))
        }
        "skill_list" => {
            let limit = limited_int(map, "limit", 50, 200)?;
            let namespace = optional_namespace(map);
            let category = map
                .get("category")
                .and_then(Value::as_str)
                .map(str::to_string);
            let conn = db_connection()?;
            let result = db::list_skills(&conn, namespace.as_deref(), category.as_deref(), limit)
                .map_err(|err| ToolOutcome::failure(err, "TOOL_EXCEPTION"))?;
            Ok(ToolOutcome::success(result))
        }
        "skill_load" => {
            let Some(skill_name) = non_empty_arg(map, "name") else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: name",
                    "MISSING_PARAMETERS",
                ));
            };
            let namespace = namespace_arg(map, "global")?;
            let conn = db_connection()?;
            let result = db::load_skill(&conn, &skill_name, &namespace)
                .map_err(|err| ToolOutcome::failure(err, "TOOL_EXCEPTION"))?;
            if result.get("success") == Some(&Value::Bool(true)) {
                Ok(ToolOutcome::success(result))
            } else {
                Ok(ToolOutcome::failure(
                    status_text(&result, "not_found"),
                    "SKILL_NOT_FOUND",
                ))
            }
        }
        "skill_update" => {
            let name_value = non_empty_arg(map, "name");
            let updates = match map.get("updates") {
                Some(Value::Object(object)) if !object.is_empty() => Some(object),
                _ => None,
            };
            let (Some(skill_name), Some(updates)) = (name_value, updates) else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameters: name and non-empty updates object",
                    "MISSING_PARAMETERS",
                ));
            };
            let namespace = namespace_arg(map, "global")?;
            let conn = db_connection()?;
            let result = db::update_skill(&conn, &skill_name, &namespace, updates)
                .map_err(|err| ToolOutcome::failure(err, "TOOL_EXCEPTION"))?;
            if result.get("success") == Some(&Value::Bool(true)) {
                Ok(ToolOutcome::success(result))
            } else {
                Ok(ToolOutcome::failure(
                    status_text(&result, "update_failed"),
                    "SKILL_UPDATE_ERROR",
                ))
            }
        }
        "skill_delete" => {
            let Some(skill_name) = non_empty_arg(map, "name") else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: name",
                    "MISSING_PARAMETERS",
                ));
            };
            let namespace = namespace_arg(map, "global")?;
            let conn = db_connection()?;
            let result = db::delete_skill(&conn, &skill_name, &namespace)
                .map_err(|err| ToolOutcome::failure(err, "TOOL_EXCEPTION"))?;
            if result.get("success") == Some(&Value::Bool(true)) {
                Ok(ToolOutcome::success(result))
            } else {
                Ok(ToolOutcome::failure(
                    status_text(&result, "not_found"),
                    "SKILL_NOT_FOUND",
                ))
            }
        }
        "skill_load_registry" => {
            let dry_run = match map.get("dry_run") {
                None => true,
                Some(Value::Bool(flag)) => *flag,
                Some(_) => {
                    return Ok(ToolOutcome::failure(
                        "dry_run must be a boolean",
                        "INVALID_PARAMETERS",
                    ));
                }
            };
            let registry_dir = match map.get("registry_dir") {
                None | Some(Value::Null) => None,
                Some(Value::String(text)) => Some(text.clone()),
                Some(other) => Some(other.to_string()),
            };
            let result = registry_loader::load_registry(registry_dir.as_deref(), dry_run)
                .map_err(|err| ToolOutcome::failure(err, "TOOL_EXCEPTION"))?;
            if result.get("success") == Some(&Value::Bool(true)) {
                Ok(ToolOutcome::success(result))
            } else {
                let error = result
                    .get("error")
                    .and_then(Value::as_str)
                    .unwrap_or("Error")
                    .to_string();
                Ok(ToolOutcome::failure(error, "SKILL_REGISTRY_ERROR"))
            }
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
