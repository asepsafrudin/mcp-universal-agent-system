//! Definisi tool (dibaca dari baseline `servers/tests/baselines/fs.json`) dan
//! handler toolset `octofs` untuk modul `fs`.

use serde_json::{Map, Value, json};

use crate::modules::fs::{audit, config, engine, hindsight};
use crate::outcome::ToolOutcome;

/// Baseline kontrak 8 tool octofs.
const FS_BASELINE: &str = include_str!("../../../../../servers/tests/baselines/fs.json");

pub fn list_tools() -> Result<Vec<Value>, String> {
    let document: Value = serde_json::from_str(FS_BASELINE).map_err(|err| err.to_string())?;
    let tools = document
        .get("tools")
        .and_then(Value::as_array)
        .cloned()
        .ok_or_else(|| "baseline fs tidak memuat tools".to_string())?;
    Ok(tools)
}

pub fn returns_text(name: &str) -> &'static str {
    match name {
        "octofs_tree" => "Dict with status, root, entries, entry_count, truncated",
        "octofs_read" => {
            "Dict with status, path, content, start_line, end_line, total_lines, truncated"
        }
        "octofs_write" => "Dict with status, path, bytes, created",
        "octofs_edit" => "Dict with status, path, replacements, lines_before, lines_after",
        "octofs_patch" => "Dict with status, path, hunks_applied, lines_before, lines_after",
        "octofs_search" => "Dict with status, matches, match_count, files_scanned, truncated",
        "octofs_find" => "Dict with status, matches, match_count, truncated",
        "octofs_git" => "Dict with status, command, output, truncated",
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

fn required_string(map: &Map<String, Value>, key: &str) -> Result<String, ToolOutcome> {
    string_arg(map, key).ok_or_else(|| {
        ToolOutcome::failure(
            format!("Missing required parameter: {key}"),
            "MISSING_PARAMETERS",
        )
    })
}

fn int_arg(map: &Map<String, Value>, key: &str, default: i64) -> i64 {
    match map.get(key) {
        Some(Value::Number(number)) => number
            .as_i64()
            .or_else(|| number.as_f64().map(|f| f as i64))
            .unwrap_or(default),
        Some(Value::String(text)) => text.trim().parse::<i64>().unwrap_or(default),
        _ => default,
    }
}

fn usize_arg(map: &Map<String, Value>, key: &str, default: usize) -> usize {
    let raw = int_arg(map, key, default as i64);
    if raw < 0 { default } else { raw as usize }
}

fn bool_arg(map: &Map<String, Value>, key: &str, default: bool) -> bool {
    match map.get(key) {
        Some(Value::Bool(flag)) => *flag,
        Some(Value::String(text)) => matches!(
            text.trim().to_ascii_lowercase().as_str(),
            "1" | "true" | "yes" | "on"
        ),
        _ => default,
    }
}

fn optional_string(map: &Map<String, Value>, key: &str) -> Option<String> {
    match map.get(key) {
        Some(Value::Null) | None => None,
        Some(Value::String(text)) => Some(text.clone()),
        Some(other) => Some(other.to_string()),
    }
}

fn engine_json(result: Result<Value, String>) -> Value {
    match result {
        Ok(value) => value,
        Err(error) => json!({ "status": "error", "error": error }),
    }
}

const AUDIT_DETAIL_KEYS: &[&str] = &[
    "bytes",
    "created",
    "replacements",
    "hunks_applied",
    "lines_before",
    "lines_after",
];

/// Catat mutasi ke `<MCP_ROOT>/logs/audit.log`; kegagalan audit tidak
/// menggagalkan tool call.
fn audit_mutation(tool: &str, path: &str, root: Option<&str>, result: &Value) {
    let cfg = config::load();
    let success = result.get("status").and_then(Value::as_str) == Some("ok");
    let mut metadata = Map::new();
    metadata.insert("root".to_string(), json!(root));
    if success {
        for key in AUDIT_DETAIL_KEYS {
            if let Some(value) = result.get(*key) {
                metadata.insert((*key).to_string(), value.clone());
            }
        }
    } else {
        metadata.insert(
            "error".to_string(),
            json!(result.get("error").and_then(Value::as_str)),
        );
    }
    let outcome = if success { "success" } else { "error" };
    let _ = audit::append(
        &cfg.mcp_root,
        tool,
        path,
        outcome,
        Some(Value::Object(metadata)),
    );
}

fn dispatch_inner(name: &str, map: &Map<String, Value>) -> Result<ToolOutcome, ToolOutcome> {
    match name {
        "octofs_tree" => {
            let cfg = config::load();
            let path = required_string(map, "path")?;
            let root = optional_string(map, "root");
            let value = engine_json(engine::tree::tree(
                &cfg,
                &path,
                root.as_deref(),
                int_arg(map, "max_depth", 3),
                bool_arg(map, "include_hidden", false),
                usize_arg(map, "max_entries", 2000),
            ));
            Ok(ToolOutcome::success(value))
        }
        "octofs_read" => {
            let cfg = config::load();
            let path = required_string(map, "path")?;
            let root = optional_string(map, "root");
            let end_line = map
                .get("end_line")
                .filter(|value| !value.is_null())
                .map(|_| int_arg(map, "end_line", -1));
            let value = engine_json(engine::read::read(
                &cfg,
                &path,
                root.as_deref(),
                int_arg(map, "start_line", 1),
                end_line,
                usize_arg(map, "max_chars", 50_000),
            ));
            Ok(ToolOutcome::success(value))
        }
        "octofs_write" => {
            let cfg = config::load();
            let path = required_string(map, "path")?;
            let content = required_string(map, "content")?;
            let root = optional_string(map, "root");
            let value = engine_json(engine::write::write(&cfg, &path, &content, root.as_deref()));
            audit_mutation("octofs_write", &path, root.as_deref(), &value);
            Ok(ToolOutcome::success(value))
        }
        "octofs_edit" => {
            let cfg = config::load();
            let path = required_string(map, "path")?;
            let old_text = required_string(map, "old_text")?;
            let new_text = required_string(map, "new_text")?;
            let root = optional_string(map, "root");
            let replace_all = bool_arg(map, "replace_all", false);
            let mut value = engine_json(engine::edit::edit(
                &cfg,
                &path,
                &old_text,
                &new_text,
                root.as_deref(),
                replace_all,
            ));
            let snapshot = value.clone();
            audit_mutation("octofs_edit", &path, root.as_deref(), &snapshot);
            let action = format!(
                "edit {}: replace {} chars with {} chars (replace_all={})",
                path,
                old_text.chars().count(),
                new_text.chars().count(),
                if replace_all { "True" } else { "False" }
            );
            value["hindsight"] =
                hindsight::status("octofs_edit", &path, root.as_deref(), &snapshot, action);
            Ok(ToolOutcome::success(value))
        }
        "octofs_patch" => {
            let cfg = config::load();
            let path = required_string(map, "path")?;
            let patch = required_string(map, "patch")?;
            let root = optional_string(map, "root");
            let mut value = engine_json(engine::patch::patch(&cfg, &path, &patch, root.as_deref()));
            let snapshot = value.clone();
            audit_mutation("octofs_patch", &path, root.as_deref(), &snapshot);
            let action = format!(
                "patch {}: apply unified diff ({} chars)",
                path,
                patch.chars().count()
            );
            value["hindsight"] =
                hindsight::status("octofs_patch", &path, root.as_deref(), &snapshot, action);
            Ok(ToolOutcome::success(value))
        }
        "octofs_search" => {
            let cfg = config::load();
            let pattern = required_string(map, "pattern")?;
            let path = required_string(map, "path")?;
            let root = optional_string(map, "root");
            let glob = optional_string(map, "glob").unwrap_or_else(|| "*".to_string());
            let value = engine_json(engine::search::search(
                &cfg,
                &pattern,
                &path,
                root.as_deref(),
                &glob,
                bool_arg(map, "case_sensitive", false),
                usize_arg(map, "max_results", 200),
                bool_arg(map, "include_hidden", false),
            ));
            Ok(ToolOutcome::success(value))
        }
        "octofs_find" => {
            let cfg = config::load();
            let pattern = required_string(map, "pattern")?;
            let path = required_string(map, "path")?;
            let root = optional_string(map, "root");
            let value = engine_json(engine::find::find(
                &cfg,
                &pattern,
                &path,
                root.as_deref(),
                usize_arg(map, "max_results", 500),
                bool_arg(map, "include_hidden", false),
            ));
            Ok(ToolOutcome::success(value))
        }
        "octofs_git" => {
            let cfg = config::load();
            let root = required_string(map, "root")?;
            let subcommand =
                optional_string(map, "subcommand").unwrap_or_else(|| "status".to_string());
            let reference = optional_string(map, "ref");
            let path = optional_string(map, "path");
            let value = engine_json(engine::git::git(
                &cfg,
                &root,
                &subcommand,
                reference.as_deref(),
                path.as_deref(),
                int_arg(map, "limit", 20),
                bool_arg(map, "staged", false),
            ));
            Ok(ToolOutcome::success(value))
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
