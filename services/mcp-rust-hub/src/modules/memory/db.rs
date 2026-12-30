//! Port Rust `servers/memory/tools/database.py` — MemForge SQLite v2 adapter.

use std::path::{Path, PathBuf};
use std::time::Duration;

use base64::Engine as _;
use chrono::Utc;
use rusqlite::types::ValueRef;
use rusqlite::{Connection, OpenFlags, OptionalExtension, Row, params, params_from_iter};
use serde_json::{Map, Value, json};
use uuid::Uuid;

use crate::modules::memory::namespace as ns;
use crate::paths::repo_root;

const _VALIDATION_STATUSES: [&str; 3] = ["pending", "verified", "rejected"];
const _QUANTIZATION_LEVELS: [&str; 2] = ["summary", "compressed"];
const KEY_TAG_PREFIX: &str = "__mcp_legacy_key__:";
const METADATA_TAG_PREFIX: &str = "__mcp_legacy_metadata__:";
const VISIBLE_FILTER: &str = "(is_archived = 0 AND (expires_at IS NULL OR julianday(expires_at) IS NULL OR julianday(expires_at) > julianday('now')))";
const MEMORY_COLUMNS: [&str; 18] = [
    "id",
    "namespace",
    "content",
    "summary",
    "category",
    "tags",
    "importance",
    "access_count",
    "quant_level",
    "memory_type",
    "validation_status",
    "source_task_id",
    "is_archived",
    "source",
    "project",
    "created_at",
    "updated_at",
    "expires_at",
];
const SELECT_COLUMNS: &str = "id, namespace, content, summary, category, tags, importance, access_count, quant_level, memory_type, validation_status, source_task_id, is_archived, source, project, created_at, updated_at, expires_at";

pub fn db_path() -> PathBuf {
    std::env::var("MEMORY_DB_PATH")
        .ok()
        .filter(|value| !value.trim().is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(|| repo_root().join("storage/admin_data/memory_v2.db"))
}

fn connect_to(path: &Path) -> rusqlite::Result<Connection> {
    let conn = Connection::open(path)?;
    conn.busy_timeout(Duration::from_secs(5))?;
    conn.execute_batch(
        "PRAGMA synchronous=NORMAL;\n\
         PRAGMA busy_timeout=5000;\n\
         PRAGMA cache_size=-32768;\n\
         PRAGMA temp_store=MEMORY;\n\
         PRAGMA mmap_size=268435456;",
    )?;
    Ok(conn)
}

pub fn get_connection() -> rusqlite::Result<Connection> {
    connect_to(&db_path())
}

fn table_columns(conn: &Connection, table: &str) -> rusqlite::Result<Vec<(String, String)>> {
    let mut statement = conn.prepare(&format!("PRAGMA table_info(\"{table}\")"))?;
    let rows = statement.query_map([], |row| {
        Ok((
            row.get::<_, String>(1)?,
            row.get::<_, Option<String>>(2)?
                .unwrap_or_default()
                .to_uppercase(),
        ))
    })?;
    let mut columns = Vec::new();
    for row in rows {
        columns.push(row?);
    }
    Ok(columns)
}

fn sorted_missing(required: &[&str], columns: &[(String, String)]) -> Vec<String> {
    let present: std::collections::HashSet<&str> =
        columns.iter().map(|(name, _)| name.as_str()).collect();
    let mut missing: Vec<String> = required
        .iter()
        .filter(|name| !present.contains(**name))
        .map(|name| (*name).to_string())
        .collect();
    missing.sort();
    missing
}

/// Validasi skema MemForge v2 (tidak membuat/memigrasi objek) — `init_database()`.
pub fn init_database_with(path: &Path) -> Result<(), String> {
    if !path.is_file() {
        return Err(format!(
            "MemForge v2 database not found: {}",
            path.to_string_lossy()
        ));
    }
    let conn = Connection::open_with_flags(path, OpenFlags::SQLITE_OPEN_READ_ONLY)
        .map_err(|err| err.to_string())?;
    let columns = table_columns(&conn, "memories").map_err(|err| err.to_string())?;
    if columns.is_empty() {
        return Err(format!(
            "MemForge v2 table 'memories' is missing in {}",
            path.to_string_lossy()
        ));
    }
    let required = [
        "id",
        "namespace",
        "content",
        "summary",
        "category",
        "tags",
        "importance",
        "access_count",
        "quant_level",
        "memory_type",
        "validation_status",
        "source_task_id",
        "is_archived",
        "source",
        "project",
        "created_at",
        "updated_at",
        "expires_at",
    ];
    let missing = sorted_missing(&required, &columns);
    if !missing.is_empty() {
        return Err(format!(
            "MemForge v2 schema mismatch in {}; missing columns: {}",
            path.to_string_lossy(),
            missing.join(", ")
        ));
    }
    let id_type = columns
        .iter()
        .find(|(name, _)| name == "id")
        .map(|(_, col_type)| col_type.clone())
        .unwrap_or_default();
    if id_type != "TEXT" {
        let shown = if id_type.is_empty() {
            "untyped".to_string()
        } else {
            id_type
        };
        return Err(format!(
            "MemForge v2 schema mismatch in {}; memories.id must be TEXT, found {shown}",
            path.to_string_lossy()
        ));
    }
    let fts_columns = table_columns(&conn, "memory_fts").map_err(|err| err.to_string())?;
    let fts_required = [
        "memory_id",
        "namespace",
        "content",
        "summary",
        "category",
        "tags",
    ];
    let fts_missing = sorted_missing(&fts_required, &fts_columns);
    if !fts_missing.is_empty() {
        return Err(format!(
            "MemForge v2 schema mismatch in {}; memory_fts missing columns: {}",
            path.to_string_lossy(),
            fts_missing.join(", ")
        ));
    }
    Ok(())
}

pub fn init_database() -> Result<(), String> {
    init_database_with(&db_path())
}

// --- Encoding helper -------------------------------------------------------

fn truthy(value: &Value) -> bool {
    match value {
        Value::Null => false,
        Value::Bool(flag) => *flag,
        Value::String(text) => !text.is_empty(),
        Value::Number(number) => number.as_f64().map(|f| f != 0.0).unwrap_or(false),
        Value::Array(items) => !items.is_empty(),
        Value::Object(map) => !map.is_empty(),
    }
}

fn encode_tag(prefix: &str, value: &Value) -> Result<String, String> {
    let raw = serde_json::to_string(value).map_err(|err| err.to_string())?;
    Ok(format!(
        "{prefix}{}",
        base64::engine::general_purpose::URL_SAFE_NO_PAD.encode(raw.as_bytes())
    ))
}

fn decode_tag(prefix: &str, tag: &str) -> Value {
    let encoded = &tag[prefix.len()..];
    let decoded = base64::engine::general_purpose::URL_SAFE_NO_PAD
        .decode(encoded)
        .or_else(|_| base64::engine::general_purpose::URL_SAFE.decode(encoded));
    match decoded {
        Ok(bytes) => serde_json::from_slice(&bytes).unwrap_or(Value::Null),
        Err(_) => Value::Null,
    }
}

pub fn legacy_id(key: &str, namespace: &str) -> String {
    Uuid::new_v5(
        &Uuid::NAMESPACE_URL,
        format!("mcp-memory:{namespace}:{key}").as_bytes(),
    )
    .to_string()
}

fn serialize_tags(tags: &Value, key: &str, metadata: &Value) -> Result<String, String> {
    let mut stored: Vec<String> = Vec::new();
    if let Value::Array(items) = tags {
        for item in items {
            if let Value::String(text) = item {
                stored.push(text.clone());
            }
        }
    }
    stored.push(encode_tag(KEY_TAG_PREFIX, &Value::String(key.to_string()))?);
    if truthy(metadata) {
        stored.push(encode_tag(METADATA_TAG_PREFIX, metadata)?);
    }
    let encoded: Vec<String> = stored
        .iter()
        .map(|tag| serde_json::to_string(tag).unwrap_or_else(|_| "\"\"".to_string()))
        .collect();
    Ok(format!("[{}]", encoded.join(", ")))
}

fn now_iso() -> String {
    Utc::now().format("%Y-%m-%dT%H:%M:%S+00:00").to_string()
}

pub fn validate_namespace(
    namespace: &str,
    write: bool,
    principal: Option<&str>,
) -> Result<String, String> {
    let clean = if write {
        ns::validate_write(Some(namespace))?
    } else {
        ns::validate_read(Some(namespace))?
    };
    if let Some(principal) = principal
        && !ns::allows(Some(principal), Some(&clean), write)
    {
        return Err(format!(
            "NAMESPACE_FORBIDDEN: principal '{principal}' tidak berhak {} namespace '{clean}'",
            if write { "menulis" } else { "membaca" }
        ));
    }
    Ok(clean)
}

fn sqlite_value_to_json(value: ValueRef<'_>) -> Value {
    match value {
        ValueRef::Null => Value::Null,
        ValueRef::Integer(number) => json!(number),
        ValueRef::Real(number) => json!(number),
        ValueRef::Text(bytes) => json!(String::from_utf8_lossy(bytes)),
        ValueRef::Blob(bytes) => json!(base64::engine::general_purpose::STANDARD.encode(bytes)),
    }
}

fn memory_from_row(row: &Row<'_>) -> rusqlite::Result<Value> {
    let mut memory = Map::new();
    for (index, name) in MEMORY_COLUMNS.iter().enumerate() {
        memory.insert(
            (*name).to_string(),
            sqlite_value_to_json(row.get_ref(index)?),
        );
    }

    let stored_tags: Vec<Value> = memory
        .get("tags")
        .and_then(Value::as_str)
        .and_then(|raw| serde_json::from_str::<Value>(raw).ok())
        .and_then(|value| value.as_array().cloned())
        .unwrap_or_default();

    let mut tags: Vec<Value> = Vec::new();
    for tag in stored_tags {
        let Some(tag) = tag.as_str() else {
            continue;
        };
        if tag.starts_with(KEY_TAG_PREFIX) {
            memory.insert("key".into(), decode_tag(KEY_TAG_PREFIX, tag));
        } else if tag.starts_with(METADATA_TAG_PREFIX) {
            memory.insert("metadata".into(), decode_tag(METADATA_TAG_PREFIX, tag));
        } else {
            tags.push(Value::String(tag.to_string()));
        }
    }
    memory.insert("tags".into(), Value::Array(tags));
    memory.entry("key".to_string()).or_insert(Value::Null);
    memory
        .entry("metadata".to_string())
        .or_insert_with(|| json!({}));
    Ok(Value::Object(memory))
}

fn update_fts(
    conn: &Connection,
    memory_id: &str,
    namespace: &str,
    content: &str,
    summary: &str,
    category: &str,
    tags: &str,
) -> rusqlite::Result<()> {
    conn.execute(
        "DELETE FROM memory_fts WHERE memory_id = ?1",
        params![memory_id],
    )?;
    conn.execute(
        "INSERT INTO memory_fts (memory_id, namespace, content, summary, category, tags)
         VALUES (?1, ?2, ?3, ?4, ?5, ?6)",
        params![memory_id, namespace, content, summary, category, tags],
    )?;
    Ok(())
}

pub struct SaveInput<'a> {
    pub key: &'a str,
    pub content: &'a str,
    pub namespace: &'a str,
    pub metadata: &'a Value,
    pub category: &'a str,
    pub memory_type: &'a str,
    pub validation_status: &'a str,
    pub source_task_id: Option<&'a str>,
    pub tags: &'a Value,
    pub importance: i64,
    pub summary: Option<&'a str>,
    pub project: Option<&'a str>,
    pub source: Option<&'a str>,
    pub expires_at: Option<&'a str>,
    pub embedding: Option<&'a Value>,
    pub principal: Option<&'a str>,
}

pub fn save_memory(input: SaveInput<'_>) -> Result<Value, String> {
    let namespace = validate_namespace(input.namespace, true, input.principal)?;
    if input.key.is_empty() || input.content.is_empty() {
        return Err("key dan content wajib diisi".to_string());
    }
    if !(1..=10).contains(&input.importance) {
        return Err("importance harus di antara 1 dan 10".to_string());
    }
    if !_VALIDATION_STATUSES.contains(&input.validation_status) {
        return Err(
            "validation_status harus salah satu dari ['pending', 'rejected', 'verified']"
                .to_string(),
        );
    }
    if input.embedding.is_some() {
        return Err(
            "embedding manual tidak didukung; gunakan jalur MemForge v2 yang menghasilkan embedding"
                .to_string(),
        );
    }

    let memory_id = legacy_id(input.key, &namespace);
    let timestamp = now_iso();
    let encoded_tags = serialize_tags(input.tags, input.key, input.metadata)?;
    let summary_value = input
        .summary
        .filter(|text| !text.is_empty())
        .unwrap_or(input.key);

    let mut conn = get_connection().map_err(|err| err.to_string())?;
    let tx = conn.transaction().map_err(|err| err.to_string())?;
    let existing: Option<String> = tx
        .query_row(
            "SELECT id FROM memories WHERE id = ?1 AND namespace = ?2",
            params![memory_id, namespace],
            |row| row.get(0),
        )
        .optional()
        .map_err(|err| err.to_string())?;

    let action = if existing.is_some() {
        tx.execute(
            "UPDATE memories SET
                content = ?1, summary = ?2, category = ?3, tags = ?4, importance = ?5,
                quant_level = 'raw', memory_type = ?6, validation_status = ?7,
                source_task_id = ?8, is_archived = 0, source = ?9, project = ?10,
                updated_at = ?11, expires_at = ?12
             WHERE id = ?13 AND namespace = ?14",
            params![
                input.content,
                summary_value,
                input.category,
                encoded_tags,
                input.importance,
                input.memory_type,
                input.validation_status,
                input.source_task_id,
                input.source,
                input.project,
                timestamp,
                input.expires_at,
                memory_id,
                namespace
            ],
        )
        .map_err(|err| err.to_string())?;
        "updated"
    } else {
        tx.execute(
            "INSERT INTO memories (
                id, namespace, content, summary, category, tags, importance,
                access_count, quant_level, memory_type, validation_status,
                source_task_id, is_archived, source, project, created_at,
                updated_at, expires_at
             ) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, 0, 'raw', ?8, ?9, ?10, 0, ?11, ?12, ?13, ?14, ?15)",
            params![
                memory_id,
                namespace,
                input.content,
                summary_value,
                input.category,
                encoded_tags,
                input.importance,
                input.memory_type,
                input.validation_status,
                input.source_task_id,
                input.source,
                input.project,
                timestamp,
                timestamp,
                input.expires_at
            ],
        )
        .map_err(|err| err.to_string())?;
        "created"
    };

    update_fts(
        &tx,
        &memory_id,
        &namespace,
        input.content,
        summary_value,
        input.category,
        &encoded_tags,
    )
    .map_err(|err| err.to_string())?;
    tx.commit().map_err(|err| err.to_string())?;

    Ok(json!({
        "success": true,
        "id": memory_id,
        "key": input.key,
        "namespace": namespace,
        "action": action,
    }))
}

fn collect_memories(
    conn: &Connection,
    where_sql: &str,
    binds: &[rusqlite::types::Value],
    order_by: &str,
    limit: i64,
    offset: i64,
) -> Result<(Vec<Value>, i64), String> {
    let sql = format!(
        "SELECT {SELECT_COLUMNS} FROM memories WHERE {where_sql} ORDER BY {order_by} LIMIT ? OFFSET ?"
    );
    let mut query_binds: Vec<rusqlite::types::Value> = binds.to_vec();
    query_binds.push(rusqlite::types::Value::Integer(limit));
    query_binds.push(rusqlite::types::Value::Integer(offset));
    let mut statement = conn.prepare(&sql).map_err(|err| err.to_string())?;
    let mut rows = statement
        .query(params_from_iter(query_binds.iter()))
        .map_err(|err| err.to_string())?;
    let mut results = Vec::new();
    while let Some(row) = rows.next().map_err(|err| err.to_string())? {
        results.push(memory_from_row(row).map_err(|err| err.to_string())?);
    }
    let count_sql = format!("SELECT COUNT(*) FROM memories WHERE {where_sql}");
    let total: i64 = conn
        .query_row(&count_sql, params_from_iter(binds.iter()), |row| row.get(0))
        .map_err(|err| err.to_string())?;
    Ok((results, total))
}

pub fn search_memories(
    query: &str,
    namespace: &str,
    limit: i64,
    offset: i64,
    category: Option<&str>,
    min_importance: i64,
    principal: Option<&str>,
) -> Result<Value, String> {
    let namespace = validate_namespace(namespace, false, principal)?;
    if query.trim().is_empty() {
        return Err("query wajib diisi".to_string());
    }
    if limit < 1 || offset < 0 {
        return Err("limit harus positif dan offset tidak boleh negatif".to_string());
    }
    let escaped = query
        .replace('\\', "\\\\")
        .replace('%', "\\%")
        .replace('_', "\\_");
    let pattern = format!("%{escaped}%");
    let mut clauses = vec![
        "namespace = ?".to_string(),
        "importance >= ?".to_string(),
        VISIBLE_FILTER.to_string(),
        "(content LIKE ? ESCAPE '\\' OR summary LIKE ? ESCAPE '\\' OR tags LIKE ? ESCAPE '\\')"
            .to_string(),
    ];
    let mut binds = vec![
        rusqlite::types::Value::Text(namespace.clone()),
        rusqlite::types::Value::Integer(min_importance),
        rusqlite::types::Value::Text(pattern.clone()),
        rusqlite::types::Value::Text(pattern.clone()),
        rusqlite::types::Value::Text(pattern),
    ];
    if let Some(category) = category.filter(|value| !value.is_empty()) {
        clauses.push("category = ?".to_string());
        binds.push(rusqlite::types::Value::Text(category.to_string()));
    }
    let where_sql = clauses.join(" AND ");
    let conn = get_connection().map_err(|err| err.to_string())?;
    let (results, total) = collect_memories(
        &conn,
        &where_sql,
        &binds,
        "importance DESC, created_at DESC",
        limit,
        offset,
    )?;
    Ok(json!({
        "success": true,
        "results": results,
        "total": total,
        "limit": limit,
        "offset": offset,
    }))
}

pub fn list_memories(
    namespace: &str,
    limit: i64,
    offset: i64,
    category: Option<&str>,
    principal: Option<&str>,
) -> Result<Value, String> {
    let namespace = validate_namespace(namespace, false, principal)?;
    if limit < 1 || offset < 0 {
        return Err("limit harus positif dan offset tidak boleh negatif".to_string());
    }
    let mut clauses = vec!["namespace = ?".to_string(), VISIBLE_FILTER.to_string()];
    let mut binds = vec![rusqlite::types::Value::Text(namespace)];
    if let Some(category) = category.filter(|value| !value.is_empty()) {
        clauses.push("category = ?".to_string());
        binds.push(rusqlite::types::Value::Text(category.to_string()));
    }
    let where_sql = clauses.join(" AND ");
    let conn = get_connection().map_err(|err| err.to_string())?;
    let (memories, total) =
        collect_memories(&conn, &where_sql, &binds, "created_at DESC", limit, offset)?;
    Ok(json!({
        "success": true,
        "memories": memories,
        "total": total,
        "limit": limit,
        "offset": offset,
    }))
}

pub fn delete_memory(key: &str, namespace: &str, principal: Option<&str>) -> Result<Value, String> {
    let namespace = validate_namespace(namespace, true, principal)?;
    let memory_id = legacy_id(key, &namespace);
    let conn = get_connection().map_err(|err| err.to_string())?;
    let changed = conn
        .execute(
            "DELETE FROM memories WHERE id = ?1 AND namespace = ?2",
            params![memory_id, namespace],
        )
        .map_err(|err| err.to_string())?;
    if changed > 0 {
        conn.execute(
            "DELETE FROM memory_fts WHERE memory_id = ?1 AND namespace = ?2",
            params![memory_id, namespace],
        )
        .map_err(|err| err.to_string())?;
    }
    let deleted = changed > 0;
    Ok(json!({
        "success": deleted,
        "deleted": deleted,
        "key": key,
    }))
}

pub fn quantize_memory(
    memory_id: &str,
    namespace: &str,
    level: &str,
    principal: Option<&str>,
) -> Result<Value, String> {
    let namespace = validate_namespace(namespace, true, principal)?;
    if !_QUANTIZATION_LEVELS.contains(&level) {
        return Err("level harus salah satu dari ['compressed', 'summary']".to_string());
    }
    let conn = get_connection().map_err(|err| err.to_string())?;
    let changed = conn
        .execute(
            "UPDATE memories SET quant_level = ?1, updated_at = ?2 WHERE id = ?3 AND namespace = ?4",
            params![level, now_iso(), memory_id, namespace],
        )
        .map_err(|err| err.to_string())?;
    let ok = changed > 0;
    Ok(json!({
        "success": ok,
        "memory_id": memory_id,
        "namespace": namespace,
        "level": level,
        "error": if ok { Value::Null } else { json!("Memory not found") },
    }))
}

pub fn evaluate_memory(
    memory_id: &str,
    namespace: &str,
    status: &str,
    principal: Option<&str>,
) -> Result<Value, String> {
    let namespace = validate_namespace(namespace, true, principal)?;
    if !_VALIDATION_STATUSES.contains(&status) {
        return Err("status harus salah satu dari ['pending', 'rejected', 'verified']".to_string());
    }
    let conn = get_connection().map_err(|err| err.to_string())?;
    let changed = conn
        .execute(
            "UPDATE memories SET validation_status = ?1, updated_at = ?2 WHERE id = ?3 AND namespace = ?4",
            params![status, now_iso(), memory_id, namespace],
        )
        .map_err(|err| err.to_string())?;
    let ok = changed > 0;
    Ok(json!({
        "success": ok,
        "memory_id": memory_id,
        "namespace": namespace,
        "status": if ok { json!(status) } else { Value::Null },
        "error": if ok { Value::Null } else { json!("Memory not found") },
    }))
}

pub fn get_memory_stats(namespace: Option<&str>, principal: Option<&str>) -> Result<Value, String> {
    let namespace = match namespace {
        Some(raw) => Some(validate_namespace(raw, false, principal)?),
        None => None,
    };
    let conn = get_connection().map_err(|err| err.to_string())?;
    let (total, by_category, by_status): (i64, Value, Value) = if let Some(namespace) = &namespace {
        let total: i64 = conn
            .query_row(
                "SELECT COUNT(*) FROM memories WHERE namespace = ?1",
                params![namespace],
                |row| row.get(0),
            )
            .map_err(|err| err.to_string())?;
        let mut categories = Map::new();
        let mut stmt = conn
            .prepare(
                "SELECT category, COUNT(*) FROM memories WHERE namespace = ?1 GROUP BY category",
            )
            .map_err(|err| err.to_string())?;
        let rows = stmt
            .query_map(params![namespace], |row| {
                Ok((row.get::<_, Option<String>>(0)?, row.get::<_, i64>(1)?))
            })
            .map_err(|err| err.to_string())?;
        for row in rows {
            let (key, count) = row.map_err(|err| err.to_string())?;
            categories.insert(key.unwrap_or_default(), json!(count));
        }
        let mut statuses = Map::new();
        let mut stmt = conn
            .prepare(
                "SELECT validation_status, COUNT(*) FROM memories WHERE namespace = ?1 GROUP BY validation_status",
            )
            .map_err(|err| err.to_string())?;
        let rows = stmt
            .query_map(params![namespace], |row| {
                Ok((row.get::<_, Option<String>>(0)?, row.get::<_, i64>(1)?))
            })
            .map_err(|err| err.to_string())?;
        for row in rows {
            let (key, count) = row.map_err(|err| err.to_string())?;
            statuses.insert(key.unwrap_or_default(), json!(count));
        }
        (total, Value::Object(categories), Value::Object(statuses))
    } else {
        let total: i64 = conn
            .query_row("SELECT COUNT(*) FROM memories", [], |row| row.get(0))
            .map_err(|err| err.to_string())?;
        let mut categories = Map::new();
        let mut stmt = conn
            .prepare("SELECT category, COUNT(*) FROM memories GROUP BY category")
            .map_err(|err| err.to_string())?;
        let rows = stmt
            .query_map([], |row| {
                Ok((row.get::<_, Option<String>>(0)?, row.get::<_, i64>(1)?))
            })
            .map_err(|err| err.to_string())?;
        for row in rows {
            let (key, count) = row.map_err(|err| err.to_string())?;
            categories.insert(key.unwrap_or_default(), json!(count));
        }
        let mut statuses = Map::new();
        let mut stmt = conn
            .prepare("SELECT validation_status, COUNT(*) FROM memories GROUP BY validation_status")
            .map_err(|err| err.to_string())?;
        let rows = stmt
            .query_map([], |row| {
                Ok((row.get::<_, Option<String>>(0)?, row.get::<_, i64>(1)?))
            })
            .map_err(|err| err.to_string())?;
        for row in rows {
            let (key, count) = row.map_err(|err| err.to_string())?;
            statuses.insert(key.unwrap_or_default(), json!(count));
        }
        (total, Value::Object(categories), Value::Object(statuses))
    };

    Ok(json!({
        "success": true,
        "total": total,
        "by_category": by_category,
        "by_status": by_status,
    }))
}
