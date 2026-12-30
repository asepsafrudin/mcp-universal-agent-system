//! Port Rust dari `servers/skills/tools/database.py` (SQLite, tanpa sqlite-vec).
//!
//! Skema dan operasi dijaga identik dengan versi Python agar dual-run dan
//! perpindahan database berjalan tanpa migrasi.

use std::collections::{HashMap, HashSet};
use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

use regex::Regex;
use rusqlite::types::Value as SqlValue;
use rusqlite::{Connection, OptionalExtension, Row, params, params_from_iter};
use serde_json::{Map, Value, json};

pub const AGENT_SKILL_NAMESPACE: &str = "workspace_agent_skills";
const MIN_SKILL_RECALL_SCORE: i64 = 4;

static TOKEN_RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"[a-z0-9]+").expect("regex valid"));

static SKILL_QUERY_STOP_WORDS: LazyLock<HashSet<&'static str>> = LazyLock::new(|| {
    [
        "about",
        "after",
        "all",
        "also",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "because",
        "been",
        "before",
        "being",
        "but",
        "by",
        "can",
        "could",
        "do",
        "does",
        "for",
        "from",
        "had",
        "has",
        "have",
        "he",
        "her",
        "here",
        "hers",
        "him",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "just",
        "may",
        "might",
        "more",
        "most",
        "my",
        "no",
        "not",
        "of",
        "on",
        "or",
        "our",
        "please",
        "she",
        "should",
        "so",
        "some",
        "than",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "to",
        "too",
        "up",
        "us",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
        "would",
        "you",
        "your",
        "agar",
        "akan",
        "atau",
        "bagaimana",
        "bahwa",
        "bisa",
        "dan",
        "dari",
        "dengan",
        "di",
        "ini",
        "itu",
        "jadi",
        "juga",
        "karena",
        "ke",
        "kepada",
        "oleh",
        "pada",
        "sebagai",
        "saya",
        "sudah",
        "tidak",
        "untuk",
        "yang",
    ]
    .into_iter()
    .collect()
});

pub fn repo_root() -> PathBuf {
    if let Ok(raw) = env::var("MCP_WORKSPACE_ROOT")
        && !raw.trim().is_empty()
    {
        return PathBuf::from(raw);
    }
    let cwd = env::current_dir().unwrap_or_else(|_| PathBuf::from("."));
    for candidate in cwd.ancestors() {
        if candidate.join("Cargo.toml").is_file() && candidate.join("storage").is_dir() {
            return candidate.to_path_buf();
        }
    }
    cwd
}

pub fn db_path() -> PathBuf {
    env::var("SKILLS_DB_PATH")
        .ok()
        .filter(|value| !value.trim().is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(|| repo_root().join("storage/admin_data/skills.sqlite"))
}

pub fn default_registry_dir() -> PathBuf {
    env::var("SKILLS_REGISTRY_DIR")
        .ok()
        .filter(|value| !value.trim().is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(|| repo_root().join("skills/registry"))
}

pub fn trusted_skill_symlink_root() -> PathBuf {
    repo_root().join(".commandcode/skills")
}

pub fn connect_to(path: &Path) -> rusqlite::Result<Connection> {
    if let Some(parent) = path.parent() {
        let _ = fs::create_dir_all(parent);
    }
    let conn = Connection::open(path)?;
    conn.execute_batch(
        "PRAGMA journal_mode=WAL;\n\
         PRAGMA synchronous=NORMAL;\n\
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

pub fn init_database_with(path: &Path) -> rusqlite::Result<()> {
    let conn = connect_to(path)?;
    conn.execute_batch(
        "CREATE TABLE IF NOT EXISTS skills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            namespace TEXT NOT NULL DEFAULT 'global',
            category TEXT DEFAULT 'general',
            description TEXT NOT NULL,
            triggers TEXT,
            prompt_template TEXT NOT NULL,
            tools_required TEXT,
            examples TEXT,
            version INTEGER DEFAULT 1,
            embedding BLOB,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(namespace, name)
        );
        CREATE INDEX IF NOT EXISTS idx_skills_namespace ON skills(namespace);
        CREATE INDEX IF NOT EXISTS idx_skills_category ON skills(category);
        CREATE INDEX IF NOT EXISTS idx_skills_name ON skills(name);
        CREATE INDEX IF NOT EXISTS idx_skills_ns_name ON skills(namespace, name);
        CREATE TRIGGER IF NOT EXISTS update_skills_timestamp
        AFTER UPDATE ON skills
        BEGIN
            UPDATE skills SET updated_at = CURRENT_TIMESTAMP WHERE id = NEW.id;
        END;",
    )?;
    Ok(())
}

pub fn init_database() -> rusqlite::Result<()> {
    init_database_with(&db_path())
}

pub fn validate_namespace(namespace: Option<&str>, allow_none: bool) -> Result<(), String> {
    match namespace {
        None => {
            if allow_none {
                Ok(())
            } else {
                Err("namespace wajib diisi".to_string())
            }
        }
        Some(raw) => {
            let clean = raw.trim();
            if clean.is_empty() {
                Err("namespace wajib diisi".to_string())
            } else if clean.eq_ignore_ascii_case("default") {
                Err("namespace 'default' dilarang; gunakan namespace resmi".to_string())
            } else {
                Ok(())
            }
        }
    }
}

fn parse_json_array(raw: Option<String>) -> Value {
    match raw {
        Some(text) if !text.trim().is_empty() => {
            serde_json::from_str::<Value>(&text).unwrap_or_else(|_| json!([]))
        }
        _ => json!([]),
    }
}

fn row_to_skill(row: &Row<'_>, include_template: bool) -> rusqlite::Result<Value> {
    let mut skill = Map::new();
    skill.insert("id".into(), json!(row.get::<_, i64>("id")?));
    skill.insert("name".into(), json!(row.get::<_, String>("name")?));
    skill.insert(
        "namespace".into(),
        json!(row.get::<_, String>("namespace")?),
    );
    skill.insert(
        "category".into(),
        json!(row.get::<_, Option<String>>("category")?),
    );
    skill.insert(
        "description".into(),
        json!(row.get::<_, String>("description")?),
    );
    skill.insert(
        "triggers".into(),
        parse_json_array(row.get::<_, Option<String>>("triggers")?),
    );
    skill.insert(
        "tools_required".into(),
        parse_json_array(row.get::<_, Option<String>>("tools_required")?),
    );
    skill.insert(
        "examples".into(),
        parse_json_array(row.get::<_, Option<String>>("examples")?),
    );
    skill.insert(
        "version".into(),
        json!(row.get::<_, Option<i64>>("version")?.unwrap_or(1)),
    );
    skill.insert(
        "created_at".into(),
        json!(row.get::<_, Option<String>>("created_at")?),
    );
    skill.insert(
        "updated_at".into(),
        json!(row.get::<_, Option<String>>("updated_at")?),
    );
    if include_template {
        skill.insert(
            "prompt_template".into(),
            json!(row.get::<_, String>("prompt_template")?),
        );
    }
    Ok(Value::Object(skill))
}

fn serialize_embedding(embedding: &[f32]) -> Vec<u8> {
    let mut bytes = Vec::with_capacity(embedding.len() * 4);
    for value in embedding {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    bytes
}

pub struct RegisterSkill<'a> {
    pub name: &'a str,
    pub description: &'a str,
    pub prompt_template: &'a str,
    pub namespace: &'a str,
    pub category: &'a str,
    pub triggers: &'a Value,
    pub tools_required: &'a Value,
    pub examples: &'a Value,
    pub version: i64,
    pub embedding: Option<Vec<f32>>,
}

pub fn register_skill(conn: &Connection, input: RegisterSkill<'_>) -> Result<Value, String> {
    validate_namespace(Some(input.namespace), false)?;
    let existing: Option<(i64, Option<i64>)> = conn
        .query_row(
            "SELECT id, version FROM skills WHERE name = ?1 AND namespace = ?2",
            params![input.name, input.namespace],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .optional()
        .map_err(|err| err.to_string())?;

    let triggers = serde_json::to_string(input.triggers).unwrap_or_else(|_| "[]".into());
    let tools_required =
        serde_json::to_string(input.tools_required).unwrap_or_else(|_| "[]".into());
    let examples = serde_json::to_string(input.examples).unwrap_or_else(|_| "[]".into());
    let embedding_blob = input.embedding.as_deref().map(serialize_embedding);

    let (skill_id, action) = if let Some((id, _)) = existing {
        conn.execute(
            "UPDATE skills SET
                category = ?1, description = ?2, triggers = ?3,
                prompt_template = ?4, tools_required = ?5, examples = ?6,
                version = ?7, embedding = ?8, updated_at = CURRENT_TIMESTAMP
             WHERE id = ?9",
            params![
                input.category,
                input.description,
                triggers,
                input.prompt_template,
                tools_required,
                examples,
                input.version,
                embedding_blob,
                id
            ],
        )
        .map_err(|err| err.to_string())?;
        (id, "updated")
    } else {
        conn.execute(
            "INSERT INTO skills (
                name, namespace, category, description, triggers,
                prompt_template, tools_required, examples, version, embedding
             ) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10)",
            params![
                input.name,
                input.namespace,
                input.category,
                input.description,
                triggers,
                input.prompt_template,
                tools_required,
                examples,
                input.version,
                embedding_blob
            ],
        )
        .map_err(|err| err.to_string())?;
        (conn.last_insert_rowid(), "registered")
    };

    Ok(json!({
        "success": true,
        "status": action,
        "id": skill_id,
        "name": input.name,
        "namespace": input.namespace,
    }))
}

fn tokenize(text: &str) -> HashSet<String> {
    TOKEN_RE
        .find_iter(&text.to_lowercase())
        .map(|m| m.as_str().to_string())
        .collect()
}

pub fn recall_skills(
    conn: &Connection,
    query: &str,
    namespace: Option<&str>,
    limit: i64,
) -> Result<Value, String> {
    validate_namespace(namespace, true)?;

    let terms: HashSet<String> = tokenize(query)
        .into_iter()
        .filter(|token| token.len() > 2 && !SKILL_QUERY_STOP_WORDS.contains(token.as_str()))
        .collect();

    let mut statement = match namespace {
        Some(_) => conn
            .prepare("SELECT * FROM skills WHERE namespace = ?1")
            .map_err(|e| e.to_string())?,
        None => conn
            .prepare("SELECT * FROM skills")
            .map_err(|e| e.to_string())?,
    };

    let mut rows = match namespace {
        Some(ns) => statement.query(params![ns]).map_err(|e| e.to_string())?,
        None => statement.query([]).map_err(|e| e.to_string())?,
    };

    let mut scored: HashMap<String, (i64, i64, Value)> = HashMap::new();
    while let Some(row) = rows.next().map_err(|e| e.to_string())? {
        let name: String = row.get("name").map_err(|e| e.to_string())?;
        let row_namespace: String = row.get("namespace").map_err(|e| e.to_string())?;
        let description: String = row
            .get::<_, Option<String>>("description")
            .map_err(|e| e.to_string())?
            .unwrap_or_default();
        let prompt_template: String = row
            .get::<_, Option<String>>("prompt_template")
            .map_err(|e| e.to_string())?
            .unwrap_or_default();
        let triggers_value = parse_json_array(
            row.get::<_, Option<String>>("triggers")
                .map_err(|e| e.to_string())?,
        );

        let name_tokens = tokenize(&name);
        let description_tokens = tokenize(&description);
        let template_tokens = tokenize(&prompt_template);
        let trigger_tokens: HashSet<String> = triggers_value
            .as_array()
            .map(|items| {
                items
                    .iter()
                    .filter_map(|item| item.as_str())
                    .flat_map(tokenize)
                    .collect()
            })
            .unwrap_or_default();

        let score = (terms.intersection(&name_tokens).count() as i64) * 8
            + (terms.intersection(&description_tokens).count() as i64) * 4
            + (terms.intersection(&trigger_tokens).count() as i64) * 6
            + (terms.intersection(&template_tokens).count() as i64);

        if score >= MIN_SKILL_RECALL_SCORE {
            let mut skill = row_to_skill(row, false).map_err(|e| e.to_string())?;
            if let Value::Object(ref mut map) = skill {
                map.insert("score".into(), json!(score));
            }
            let priority = i64::from(row_namespace == AGENT_SKILL_NAMESPACE);
            let candidate = (score, priority, skill);
            let replace = match scored.get(&name) {
                Some(current) => (candidate.0, candidate.1) > (current.0, current.1),
                None => true,
            };
            if replace {
                scored.insert(name, candidate);
            }
        }
    }

    let mut ranked: Vec<(i64, i64, Value)> = scored.into_values().collect();
    ranked.sort_by_key(|item| (std::cmp::Reverse(item.0), std::cmp::Reverse(item.1)));
    let take = limit.max(0) as usize;
    let results: Vec<Value> = ranked
        .into_iter()
        .take(take)
        .map(|(_, _, skill)| skill)
        .collect();

    Ok(json!({
        "success": true,
        "results": results,
        "total": results.len(),
        "limit": limit,
        "query": query,
        "namespace": namespace,
    }))
}

pub fn list_skills(
    conn: &Connection,
    namespace: Option<&str>,
    category: Option<&str>,
    limit: i64,
) -> Result<Value, String> {
    validate_namespace(namespace, true)?;

    let mut sql = String::from("SELECT * FROM skills");
    let mut conditions: Vec<&str> = Vec::new();
    let mut binds: Vec<SqlValue> = Vec::new();
    if let Some(ns) = namespace {
        conditions.push("namespace = ?");
        binds.push(SqlValue::Text(ns.to_string()));
    }
    if let Some(cat) = category {
        conditions.push("category = ?");
        binds.push(SqlValue::Text(cat.to_string()));
    }
    if !conditions.is_empty() {
        sql.push_str(" WHERE ");
        sql.push_str(&conditions.join(" AND "));
    }
    sql.push_str(" ORDER BY namespace ASC, name ASC LIMIT ?");
    binds.push(SqlValue::Integer(limit));

    let mut statement = conn.prepare(&sql).map_err(|e| e.to_string())?;
    let mut rows = statement
        .query(params_from_iter(binds.iter()))
        .map_err(|e| e.to_string())?;
    let mut skills = Vec::new();
    while let Some(row) = rows.next().map_err(|e| e.to_string())? {
        skills.push(row_to_skill(row, false).map_err(|e| e.to_string())?);
    }
    let count = skills.len();
    Ok(json!({
        "success": true,
        "skills": skills,
        "count": count,
        "limit": limit,
    }))
}

pub fn load_skill(conn: &Connection, name: &str, namespace: &str) -> Result<Value, String> {
    validate_namespace(Some(namespace), false)?;
    let mut statement = conn
        .prepare("SELECT * FROM skills WHERE name = ?1 AND namespace = ?2")
        .map_err(|e| e.to_string())?;
    let skill = statement
        .query_row(params![name, namespace], |row| row_to_skill(row, true))
        .optional()
        .map_err(|e| e.to_string())?;

    match skill {
        Some(skill) => Ok(json!({
            "success": true,
            "status": "loaded",
            "skill": skill,
        })),
        None => Ok(json!({
            "success": false,
            "status": "not_found",
            "name": name,
            "namespace": namespace,
        })),
    }
}

fn json_to_sql_value(value: &Value) -> SqlValue {
    match value {
        Value::Null => SqlValue::Null,
        Value::Bool(flag) => SqlValue::Integer(i64::from(*flag)),
        Value::Number(number) => {
            if let Some(int) = number.as_i64() {
                SqlValue::Integer(int)
            } else {
                SqlValue::Real(number.as_f64().unwrap_or(0.0))
            }
        }
        Value::String(text) => SqlValue::Text(text.clone()),
        other => SqlValue::Text(other.to_string()),
    }
}

fn json_field_text(value: &Value) -> String {
    let falsy = match value {
        Value::Null => true,
        Value::Bool(flag) => !*flag,
        Value::Number(n) => n.as_f64().map(|f| f == 0.0).unwrap_or(false),
        Value::String(s) => s.is_empty(),
        Value::Array(items) => items.is_empty(),
        Value::Object(map) => map.is_empty(),
    };
    if falsy {
        "[]".to_string()
    } else {
        serde_json::to_string(value).unwrap_or_else(|_| "[]".into())
    }
}

pub fn update_skill(
    conn: &Connection,
    name: &str,
    namespace: &str,
    updates: &Map<String, Value>,
) -> Result<Value, String> {
    validate_namespace(Some(namespace), false)?;

    let scalar_fields = ["category", "description", "prompt_template", "version"];
    let json_fields = ["triggers", "tools_required", "examples"];

    let mut clauses: Vec<String> = Vec::new();
    let mut binds: Vec<SqlValue> = Vec::new();

    for (field, value) in updates {
        if scalar_fields.contains(&field.as_str()) {
            clauses.push(format!("{field} = ?"));
            binds.push(json_to_sql_value(value));
        } else if json_fields.contains(&field.as_str()) {
            clauses.push(format!("{field} = ?"));
            binds.push(SqlValue::Text(json_field_text(value)));
        }
    }

    if clauses.is_empty() {
        return Ok(json!({
            "success": false,
            "status": "no_valid_fields",
            "name": name,
            "namespace": namespace,
            "allowed_fields": [
                "category", "description", "examples", "prompt_template",
                "tools_required", "triggers", "version"
            ],
        }));
    }

    binds.push(SqlValue::Text(name.to_string()));
    binds.push(SqlValue::Text(namespace.to_string()));
    let sql = format!(
        "UPDATE skills SET {} WHERE name = ? AND namespace = ?",
        clauses.join(", ")
    );
    let changed = conn
        .execute(&sql, params_from_iter(binds.iter()))
        .map_err(|e| e.to_string())?;

    if changed > 0 {
        Ok(json!({
            "success": true,
            "status": "updated",
            "name": name,
            "namespace": namespace,
        }))
    } else {
        Ok(json!({
            "success": false,
            "status": "not_found",
            "name": name,
            "namespace": namespace,
        }))
    }
}

pub fn delete_skill(conn: &Connection, name: &str, namespace: &str) -> Result<Value, String> {
    validate_namespace(Some(namespace), false)?;
    let changed = conn
        .execute(
            "DELETE FROM skills WHERE name = ?1 AND namespace = ?2",
            params![name, namespace],
        )
        .map_err(|e| e.to_string())?;
    if changed > 0 {
        Ok(json!({
            "success": true,
            "status": "deleted",
            "name": name,
            "namespace": namespace,
        }))
    } else {
        Ok(json!({
            "success": false,
            "status": "not_found",
            "name": name,
            "namespace": namespace,
        }))
    }
}

pub fn get_stats(conn: &Connection, namespace: Option<&str>) -> Result<Value, String> {
    let (total, by_category, namespaces): (i64, Value, Vec<String>) = if let Some(ns) = namespace {
        let total: i64 = conn
            .query_row(
                "SELECT COUNT(*) FROM skills WHERE namespace = ?1",
                params![ns],
                |row| row.get(0),
            )
            .map_err(|e| e.to_string())?;
        let mut category_map = Map::new();
        let mut stmt = conn
            .prepare("SELECT category, COUNT(*) FROM skills WHERE namespace = ?1 GROUP BY category")
            .map_err(|e| e.to_string())?;
        let rows = stmt
            .query_map(params![ns], |row| {
                Ok((row.get::<_, Option<String>>(0)?, row.get::<_, i64>(1)?))
            })
            .map_err(|e| e.to_string())?;
        for row in rows {
            let (cat, count) = row.map_err(|e| e.to_string())?;
            category_map.insert(cat.unwrap_or_default(), json!(count));
        }
        (total, Value::Object(category_map), vec![ns.to_string()])
    } else {
        let total: i64 = conn
            .query_row("SELECT COUNT(*) FROM skills", [], |row| row.get(0))
            .map_err(|e| e.to_string())?;
        let mut category_map = Map::new();
        let mut stmt = conn
            .prepare("SELECT category, COUNT(*) FROM skills GROUP BY category")
            .map_err(|e| e.to_string())?;
        let rows = stmt
            .query_map([], |row| {
                Ok((row.get::<_, Option<String>>(0)?, row.get::<_, i64>(1)?))
            })
            .map_err(|e| e.to_string())?;
        for row in rows {
            let (cat, count) = row.map_err(|e| e.to_string())?;
            category_map.insert(cat.unwrap_or_default(), json!(count));
        }
        let mut namespaces = Vec::new();
        let mut stmt = conn
            .prepare("SELECT DISTINCT namespace FROM skills")
            .map_err(|e| e.to_string())?;
        let rows = stmt
            .query_map([], |row| row.get::<_, String>(0))
            .map_err(|e| e.to_string())?;
        for row in rows {
            namespaces.push(row.map_err(|e| e.to_string())?);
        }
        (total, Value::Object(category_map), namespaces)
    };

    let embedded: i64 = conn
        .query_row(
            "SELECT COUNT(*) FROM skills WHERE embedding IS NOT NULL",
            [],
            |row| row.get(0),
        )
        .map_err(|e| e.to_string())?;

    Ok(json!({
        "success": true,
        "namespace": namespace,
        "namespaces": namespaces,
        "total": total,
        "by_category": by_category,
        "embedded_skills": embedded,
    }))
}

#[allow(dead_code)]
pub fn is_agent_skill_namespace(namespace: &str) -> bool {
    namespace == AGENT_SKILL_NAMESPACE
}
