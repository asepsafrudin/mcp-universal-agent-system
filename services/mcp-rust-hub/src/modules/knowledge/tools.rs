//! Definisi & handler 5 tool `knowledge` (kontrak dari `baselines/knowledge.json`).

use serde_json::{Map, Value, json};

use crate::modules::knowledge::{db, index, namespace, resolve_root};
use crate::outcome::ToolOutcome;

const KNOWLEDGE_BASELINE: &str =
    include_str!("../../../../../servers/tests/baselines/knowledge.json");

pub fn list_tools() -> Result<Vec<Value>, String> {
    let document: Value =
        serde_json::from_str(KNOWLEDGE_BASELINE).map_err(|err| err.to_string())?;
    document
        .get("tools")
        .and_then(Value::as_array)
        .cloned()
        .ok_or_else(|| "baseline knowledge tidak memuat tools".to_string())
}

pub fn returns_text(name: &str) -> &'static str {
    match name {
        "knowledge_forget_project" => "Dict with deleted chunk/file counts",
        "knowledge_index" => {
            "Dict with index counts, verification (embedded_chunks vs chunk_count), and per-file details"
        }
        "knowledge_reindex" => "Dict with deletion + reindex counts",
        "knowledge_search" => "Dict with ranked chunks (project, file_path, content, score)",
        "knowledge_stats" => "Dict with chunk_count, file_count, total_chars, embedded_chunks",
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

fn optional_string(map: &Map<String, Value>, key: &str) -> Result<Option<String>, ToolOutcome> {
    match map.get(key) {
        None | Some(Value::Null) => Ok(None),
        Some(Value::String(text)) => Ok(Some(text.clone())),
        Some(other) => Err(ToolOutcome::failure(
            format!("{key} harus berupa string, ditemukan: {other}"),
            "TOOL_EXCEPTION",
        )),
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

fn optional_int(map: &Map<String, Value>, key: &str) -> Result<Option<i64>, ToolOutcome> {
    match map.get(key) {
        None | Some(Value::Null) => Ok(None),
        Some(value) => parse_int(value).map(Some).ok_or_else(|| {
            ToolOutcome::failure(
                format!("invalid literal for int() with base 10: '{value}'"),
                "TOOL_EXCEPTION",
            )
        }),
    }
}

fn flag_arg(map: &Map<String, Value>, key: &str, default: bool) -> bool {
    match map.get(key) {
        None => default,
        Some(value) => truthy(Some(value)),
    }
}

fn dispatch_inner(name: &str, map: &Map<String, Value>) -> Result<ToolOutcome, ToolOutcome> {
    match name {
        "knowledge_index" => {
            let Some(project) = non_empty_arg(map, "project") else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: project",
                    "MISSING_PARAMETERS",
                ));
            };
            let root = optional_string(map, "root")?;
            let max_files = optional_int(map, "max_files")?;
            let force = flag_arg(map, "force", false);
            let use_embeddings = flag_arg(map, "use_embeddings", true);

            let result =
                index::run_index(&project, root.as_deref(), max_files, force, use_embeddings);
            if result.get("success") == Some(&Value::Bool(true)) {
                Ok(ToolOutcome::success(result))
            } else {
                let error = result
                    .get("error")
                    .and_then(Value::as_str)
                    .unwrap_or("Indexing gagal")
                    .to_string();
                let code = result
                    .get("error_code")
                    .and_then(Value::as_str)
                    .unwrap_or("KNOWLEDGE_INDEX_ERROR")
                    .to_string();
                Ok(ToolOutcome::failure(error, code))
            }
        }
        "knowledge_search" => {
            let Some(query) = non_empty_arg(map, "query") else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: query",
                    "MISSING_PARAMETERS",
                ));
            };
            let project = optional_string(map, "project")?;
            let project = project.filter(|value| !value.is_empty());
            let limit = optional_int(map, "limit")?.unwrap_or(5);
            let mode = optional_string(map, "mode")?;
            let conn = db::get_connection()
                .map_err(|err| ToolOutcome::failure(err.to_string(), "TOOL_EXCEPTION"))?;
            let result =
                db::search_chunks(&conn, &query, project.as_deref(), limit, mode.as_deref())
                    .map_err(|err| ToolOutcome::failure(err, "TOOL_EXCEPTION"))?;
            Ok(ToolOutcome::success(result))
        }
        "knowledge_stats" => {
            let project = optional_string(map, "project")?;
            let conn = db::get_connection()
                .map_err(|err| ToolOutcome::failure(err.to_string(), "TOOL_EXCEPTION"))?;
            let result = db::get_stats(&conn, project.as_deref())
                .map_err(|err| ToolOutcome::failure(err, "TOOL_EXCEPTION"))?;
            Ok(ToolOutcome::success(result))
        }
        "knowledge_forget_project" => {
            let Some(project) = non_empty_arg(map, "project") else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: project",
                    "MISSING_PARAMETERS",
                ));
            };
            let conn = db::get_connection()
                .map_err(|err| ToolOutcome::failure(err.to_string(), "TOOL_EXCEPTION"))?;
            let result = db::forget_project(&conn, &project)
                .map_err(|err| ToolOutcome::failure(err, "TOOL_EXCEPTION"))?;
            Ok(ToolOutcome::success(result))
        }
        "knowledge_reindex" => {
            let Some(project) = non_empty_arg(map, "project") else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: project",
                    "MISSING_PARAMETERS",
                ));
            };
            let clean_project = match namespace::validate_project(Some(&project)) {
                Ok(clean) => clean,
                Err(err) => return Ok(ToolOutcome::failure(err.message, err.code)),
            };
            let root = optional_string(map, "root")?;
            let (resolved_root, root_error) = resolve_root(&clean_project, root.as_deref());
            let Some(resolved_root) = resolved_root else {
                return Ok(ToolOutcome::failure(
                    format!("Root indeksasi ditolak: {root_error}"),
                    root_error,
                ));
            };
            let max_files = optional_int(map, "max_files")?;
            let use_embeddings = flag_arg(map, "use_embeddings", true);

            let conn = db::get_connection()
                .map_err(|err| ToolOutcome::failure(err.to_string(), "TOOL_EXCEPTION"))?;
            let deleted = db::forget_project(&conn, &clean_project)
                .map_err(|err| ToolOutcome::failure(err, "TOOL_EXCEPTION"))?;
            drop(conn);

            let reindex = index::run_index(
                &clean_project,
                Some(&resolved_root.to_string_lossy()),
                max_files,
                true,
                use_embeddings,
            );
            if reindex.get("success") != Some(&Value::Bool(true)) {
                let error = reindex
                    .get("error")
                    .and_then(Value::as_str)
                    .unwrap_or("Reindex gagal")
                    .to_string();
                let code = reindex
                    .get("error_code")
                    .and_then(Value::as_str)
                    .unwrap_or("KNOWLEDGE_REINDEX_ERROR")
                    .to_string();
                return Ok(ToolOutcome::failure(error, code));
            }
            Ok(ToolOutcome::success(json!({
                "success": true,
                "project": clean_project,
                "deleted": deleted,
                "reindexed": {
                    "files_indexed": reindex.get("files_indexed"),
                    "files_skipped": reindex.get("files_skipped"),
                    "files_errors": reindex.get("files_errors"),
                    "total_chunks": reindex.get("total_chunks"),
                    "chunks_without_embedding": reindex.get("chunks_without_embedding"),
                },
                "verification": reindex.get("verification"),
            })))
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
