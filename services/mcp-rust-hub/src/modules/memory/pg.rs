//! Port `servers/memory/tools/postgres_tools.py` — read-only PostgreSQL access
//! (`db_*`) dan MemForge LTM pgvector (`ltm_*`).

use std::collections::HashMap;
use std::sync::LazyLock;
use std::time::Duration;

use chrono::{DateTime, Local, NaiveDate, NaiveDateTime};
use postgres::types::Type;
use postgres::{Client, NoTls, Row, Transaction};
use regex::Regex;
use reqwest::blocking::Client as HttpClient;
use serde_json::{Map, Value, json};
use uuid::Uuid;

use crate::envcfg;
use crate::modules::knowledge::security::scrub_sensitive_data;

const LTM_NAMESPACE: &str = "shared_tech";
const MEMORY_TYPES: [&str; 3] = ["episodic", "semantic", "procedural"];
const EMBEDDING_DIMENSIONS: usize = 384;
const EMBEDDING_MODEL: &str = "all-minilm";
const MAX_SELECT_ROWS: i64 = 50;
const MAX_SELECT_COLUMNS: usize = 20;
const MAX_RESPONSE_BYTES: usize = 100_000;
const DENIED_TABLES: [&str; 1] = ["member_profiles"];

static IDENTIFIER_RE: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$").expect("regex valid"));
static SECRET_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)(password|passwd|secret|token|credential|api.?key|private.?key|embedding)")
        .expect("regex valid")
});
static PII_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(
        r"(?i)(?:^|_)(email|phone|whatsapp|canonical_user_id|ethics|name|nik|alamat|jabatan|birth|tanggal_lahir)(?:$|_)",
    )
    .expect("regex valid")
});

#[derive(Debug, Clone)]
pub struct PgError {
    pub class: &'static str,
    pub message: String,
}

impl PgError {
    fn value(message: impl Into<String>) -> Self {
        Self {
            class: "ValueError",
            message: message.into(),
        }
    }

    fn runtime(message: impl Into<String>) -> Self {
        Self {
            class: "RuntimeError",
            message: message.into(),
        }
    }

    fn operational(message: impl Into<String>) -> Self {
        Self {
            class: "OperationalError",
            message: message.into(),
        }
    }

    pub fn formatted(&self) -> String {
        scrub_sensitive_data(&format!("{}: {}", self.class, self.message))
    }
}

fn is_sensitive(identifier: &str) -> bool {
    SECRET_RE.is_match(identifier) || PII_RE.is_match(identifier)
}

fn required_filter(table: &str) -> Option<&'static str> {
    match table {
        "memories" => Some("namespace"),
        "satria_private_correspondence" => Some("tenant_id"),
        "satria_user_profiles" => Some("tenant_id"),
        _ => None,
    }
}

fn database_dsn() -> Result<String, PgError> {
    if !envcfg::truthy("MCP_MEMORY_POSTGRES_ENABLED", &["1", "true", "yes"]) {
        return Err(PgError::runtime(
            "PostgreSQL MCP access is disabled; enable it in the MCP server environment.",
        ));
    }
    let dsn = envcfg::get("POSTGRES_URL")
        .filter(|value| !value.is_empty())
        .or_else(|| envcfg::get("DATABASE_URL").filter(|value| !value.is_empty()));
    dsn.ok_or_else(|| {
        PgError::runtime("POSTGRES_URL or DATABASE_URL was not found by the workspace env loader.")
    })
}

fn connect(readonly: bool) -> Result<Client, PgError> {
    let dsn = database_dsn()?;
    let mut config: postgres::Config = dsn
        .parse()
        .map_err(|err: postgres::Error| PgError::operational(err.to_string()))?;
    let _ = &mut config;
    let mut client = config
        .connect_timeout(Duration::from_secs(5))
        .connect(NoTls)
        .map_err(|err| PgError::operational(err.to_string()))?;
    if readonly {
        client
            .batch_execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
            .map_err(|err| PgError::operational(err.to_string()))?;
    }
    Ok(client)
}

fn set_memory_namespace(tx: &mut Transaction<'_>, namespace: &str) -> Result<(), PgError> {
    tx.query(
        "SELECT set_config('app.namespace', $1, true)",
        &[&namespace],
    )
    .map_err(|err| PgError::operational(err.to_string()))?;
    Ok(())
}

fn embedding_url() -> String {
    envcfg::get("OLLAMA_URL")
        .filter(|value| !value.trim().is_empty())
        .unwrap_or_else(|| "http://127.0.0.1:11434".to_string())
        .trim_end_matches('/')
        .to_string()
}

pub fn embed(text: &str) -> Result<String, PgError> {
    let client = HttpClient::builder()
        .no_proxy()
        .timeout(Duration::from_secs(15))
        .build()
        .map_err(|err| PgError::runtime(err.to_string()))?;
    let snippet: String = text.chars().take(1500).collect();
    let response = client
        .post(format!("{}/api/embeddings", embedding_url()))
        .json(&json!({"model": EMBEDDING_MODEL, "prompt": snippet}))
        .send()
        .map_err(|err| PgError {
            class: "ConnectError",
            message: err.to_string(),
        })?;
    let status = response.status();
    if !status.is_success() {
        return Err(PgError {
            class: "HTTPStatusError",
            message: format!("HTTP status {} from embedding endpoint", status.as_u16()),
        });
    }
    let payload: Value = response.json().map_err(|err| PgError {
        class: "JSONDecodeError",
        message: err.to_string(),
    })?;
    let Some(items) = payload.get("embedding").and_then(Value::as_array) else {
        return Err(PgError::runtime(format!(
            "Embedding model returned an invalid vector; expected {EMBEDDING_DIMENSIONS} dimensions."
        )));
    };
    if items.len() != EMBEDDING_DIMENSIONS {
        return Err(PgError::runtime(format!(
            "Embedding model returned an invalid vector; expected {EMBEDDING_DIMENSIONS} dimensions."
        )));
    }
    let mut values: Vec<f64> = Vec::with_capacity(items.len());
    for item in items {
        let Some(number) = item.as_f64() else {
            return Err(PgError::runtime(
                "Embedding model returned an invalid vector; expected 384 dimensions.",
            ));
        };
        if !number.is_finite() {
            return Err(PgError::runtime(
                "Embedding model returned non-finite vector values.",
            ));
        }
        values.push(number);
    }
    Ok(format!(
        "[{}]",
        values
            .iter()
            .map(|value| value.to_string())
            .collect::<Vec<_>>()
            .join(",")
    ))
}

fn public_tables(tx: &mut Transaction<'_>) -> Result<Vec<String>, PgError> {
    let rows = tx
        .query(
            "SELECT table_name FROM information_schema.tables
             WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
             ORDER BY table_name",
            &[],
        )
        .map_err(|err| PgError::operational(err.to_string()))?;
    Ok(rows.iter().map(|row| row.get::<_, String>(0)).collect())
}

fn table_columns(
    tx: &mut Transaction<'_>,
    table: &str,
) -> Result<Vec<(String, String, String)>, PgError> {
    if !IDENTIFIER_RE.is_match(table) {
        return Err(PgError::value("Invalid table identifier."));
    }
    if DENIED_TABLES.contains(&table) {
        return Err(PgError::value(format!(
            "Table '{table}' is not exposed through db_select."
        )));
    }
    if is_sensitive(table) {
        return Err(PgError::value(
            "Access to credential-bearing tables is not exposed.",
        ));
    }
    let rows = tx
        .query(
            "SELECT column_name, udt_name, is_nullable FROM information_schema.columns
             WHERE table_schema = 'public' AND table_name = $1
             ORDER BY ordinal_position",
            &[&table],
        )
        .map_err(|err| PgError::operational(err.to_string()))?;
    if rows.is_empty() {
        return Err(PgError::value(format!(
            "Public table '{table}' does not exist or is not accessible."
        )));
    }
    Ok(rows
        .iter()
        .map(|row| {
            (
                row.get::<_, String>(0),
                row.get::<_, String>(1),
                row.get::<_, String>(2),
            )
        })
        .collect())
}

fn isoformat_naive(value: &NaiveDateTime) -> String {
    let micros = value.and_utc().timestamp_subsec_micros();
    if micros == 0 {
        value.format("%Y-%m-%dT%H:%M:%S").to_string()
    } else {
        value.format("%Y-%m-%dT%H:%M:%S%.6f").to_string()
    }
}

fn isoformat_local(value: &DateTime<Local>) -> String {
    // psycopg2 mengembalikan timestamptz dalam timezone sesi (WIB) dengan offset.
    let micros = value.timestamp_subsec_micros();
    if micros == 0 {
        value.format("%Y-%m-%dT%H:%M:%S%:z").to_string()
    } else {
        value.format("%Y-%m-%dT%H:%M:%S%.6f%:z").to_string()
    }
}

fn float_json(value: f64) -> Value {
    if value.is_finite() {
        json!(value)
    } else {
        json!(value.to_string())
    }
}

pub fn ltm_stats() -> Result<Value, PgError> {
    let mut client = connect(true)?;
    let mut tx = client
        .transaction()
        .map_err(|err| PgError::operational(err.to_string()))?;
    set_memory_namespace(&mut tx, LTM_NAMESPACE)?;
    let row = tx
        .query_one(
            "SELECT COUNT(*), AVG(importance), MAX(updated_at)
             FROM public.memories WHERE namespace = $1",
            &[&LTM_NAMESPACE],
        )
        .map_err(|err| PgError::operational(err.to_string()))?;
    let total: i64 = row.get(0);
    let average: Option<f64> = row.get(1);
    let updated: Option<DateTime<Local>> = row.get(2);

    let type_rows = tx
        .query(
            "SELECT COALESCE(memory_type, 'episodic'), COUNT(*)
             FROM public.memories WHERE namespace = $1
             GROUP BY memory_type ORDER BY memory_type",
            &[&LTM_NAMESPACE],
        )
        .map_err(|err| PgError::operational(err.to_string()))?;
    let mut by_type = Map::new();
    for item in type_rows {
        let kind: String = item.get(0);
        let count: i64 = item.get(1);
        by_type.insert(kind, json!(count));
    }

    Ok(json!({
        "namespace": LTM_NAMESPACE,
        "total_memories": total,
        "average_importance": average,
        "last_updated": updated.as_ref().map(isoformat_local),
        "by_type": Value::Object(by_type),
    }))
}

pub fn ltm_search(vector: &str, limit: i64) -> Result<Value, PgError> {
    let mut client = connect(true)?;
    let mut tx = client
        .transaction()
        .map_err(|err| PgError::operational(err.to_string()))?;
    set_memory_namespace(&mut tx, LTM_NAMESPACE)?;
    let sql = format!(
        "SELECT id::text, key, content, importance, memory_type,
                (embedding <=> '{vector}'::vector) AS distance
         FROM public.memories
         WHERE namespace = $1 AND embedding IS NOT NULL
         ORDER BY embedding <=> '{vector}'::vector
         LIMIT $2"
    );
    let rows = tx
        .query(&sql, &[&LTM_NAMESPACE, &limit])
        .map_err(|err| PgError::operational(err.to_string()))?;
    let mut memories = Vec::with_capacity(rows.len());
    for row in rows {
        let id: String = row.get(0);
        let key: Option<String> = row.get(1);
        let content: String = row.get(2);
        let importance: Option<f64> = row.get(3);
        let memory_type: Option<String> = row.get(4);
        let distance: Option<f64> = row.get(5);
        let mut item = Map::new();
        item.insert("id".into(), json!(id));
        item.insert("key".into(), key.map_or(Value::Null, Value::String));
        item.insert("content".into(), json!(content));
        item.insert(
            "importance".into(),
            importance.map_or(Value::Null, float_json),
        );
        item.insert(
            "memory_type".into(),
            memory_type.map_or(Value::Null, Value::String),
        );
        item.insert("distance".into(), distance.map_or(Value::Null, float_json));
        memories.push(Value::Object(item));
    }
    Ok(json!({
        "namespace": LTM_NAMESPACE,
        "strategy": "pgvector",
        "count": memories.len(),
        "memories": memories,
    }))
}

pub fn ltm_save(
    content: &str,
    vector: &str,
    importance: f64,
    memory_type: &str,
) -> Result<Value, PgError> {
    let key = format!("copilot_{}", Uuid::new_v4().simple());
    let metadata = r#"{"source": "copilot-mcp", "embedding_model": "all-minilm"}"#;
    let mut client = connect(false)?;
    let mut tx = client
        .transaction()
        .map_err(|err| PgError::operational(err.to_string()))?;
    set_memory_namespace(&mut tx, LTM_NAMESPACE)?;
    let sql = format!(
        "INSERT INTO public.memories
            (namespace, key, content, metadata, embedding, importance, memory_type, agent_id, updated_at)
         VALUES ($1, $2, $3, '{metadata}'::jsonb, '{vector}'::vector, $4, $5, $6, NOW())
         RETURNING id::text"
    );
    let row = tx
        .query_one(
            &sql,
            &[
                &LTM_NAMESPACE,
                &key,
                &content,
                &importance,
                &memory_type,
                &"copilot",
            ],
        )
        .map_err(|err| PgError::operational(err.to_string()))?;
    let memory_id: String = row.get(0);
    tx.commit()
        .map_err(|err| PgError::operational(err.to_string()))?;
    Ok(json!({
        "status": "stored",
        "memory_id": memory_id,
        "namespace": LTM_NAMESPACE,
        "key": key,
    }))
}

pub fn list_tables() -> Result<Value, PgError> {
    let mut client = connect(true)?;
    let mut tx = client
        .transaction()
        .map_err(|err| PgError::operational(err.to_string()))?;
    let tables = public_tables(&mut tx)?;
    Ok(json!({
        "schema": "public",
        "count": tables.len(),
        "tables": tables,
    }))
}

pub fn describe_table(table: &str) -> Result<Value, PgError> {
    let mut client = connect(true)?;
    let mut tx = client
        .transaction()
        .map_err(|err| PgError::operational(err.to_string()))?;
    let columns = table_columns(&mut tx, table)?;
    let columns_json: Vec<Value> = columns
        .into_iter()
        .map(|(name, data_type, nullable)| {
            json!({
                "name": name,
                "type": data_type,
                "nullable": nullable == "YES",
            })
        })
        .collect();
    Ok(json!({
        "schema": "public",
        "table": table,
        "columns": columns_json,
    }))
}

fn python_str(value: &Value) -> String {
    match value {
        Value::Null => "None".to_string(),
        Value::Bool(flag) => {
            if *flag {
                "True".to_string()
            } else {
                "False".to_string()
            }
        }
        Value::String(text) => text.clone(),
        other => other.to_string(),
    }
}

fn python_list_repr(items: &[String]) -> String {
    let rendered: Vec<String> = items
        .iter()
        .map(|item| format!("'{}'", item.replace('\'', "\\'")))
        .collect();
    format!("[{}]", rendered.join(", "))
}

fn sql_literal(value: &Value) -> String {
    match value {
        Value::Null => "NULL".to_string(),
        Value::Bool(flag) => {
            if *flag {
                "TRUE".to_string()
            } else {
                "FALSE".to_string()
            }
        }
        Value::Number(number) => number.to_string(),
        Value::String(text) => format!("'{}'", text.replace('\'', "''")),
        other => format!("'{}'", other.to_string().replace('\'', "''")),
    }
}

fn select_expression(name: &str, udt_name: &str) -> String {
    let lowered = udt_name.to_lowercase();
    let cast_text = matches!(
        lowered.as_str(),
        "uuid"
            | "numeric"
            | "decimal"
            | "time"
            | "timetz"
            | "interval"
            | "inet"
            | "cidr"
            | "macaddr"
            | "macaddr8"
            | "money"
            | "bit"
            | "varbit"
            | "xml"
            | "vector"
    ) || lowered.starts_with('_');
    if lowered == "numeric" || lowered == "decimal" {
        format!("\"{name}\"::float8 AS \"{name}\"")
    } else if cast_text {
        format!("\"{name}\"::text AS \"{name}\"")
    } else {
        format!("\"{name}\"")
    }
}

fn row_value_to_json(row: &Row, index: usize) -> Value {
    let column = &row.columns()[index];
    let column_type = column.type_();
    match *column_type {
        Type::BOOL => match row.try_get::<_, Option<bool>>(index) {
            Ok(Some(value)) => json!(value),
            Ok(None) => Value::Null,
            Err(_) => Value::Null,
        },
        Type::INT2 => match row.try_get::<_, Option<i16>>(index) {
            Ok(Some(value)) => json!(value),
            _ => Value::Null,
        },
        Type::INT4 => match row.try_get::<_, Option<i32>>(index) {
            Ok(Some(value)) => json!(value),
            _ => Value::Null,
        },
        Type::INT8 => match row.try_get::<_, Option<i64>>(index) {
            Ok(Some(value)) => json!(value),
            _ => Value::Null,
        },
        Type::FLOAT4 => match row.try_get::<_, Option<f32>>(index) {
            Ok(Some(value)) => float_json(f64::from(value)),
            _ => Value::Null,
        },
        Type::FLOAT8 => match row.try_get::<_, Option<f64>>(index) {
            Ok(Some(value)) => float_json(value),
            _ => Value::Null,
        },
        Type::JSON | Type::JSONB => match row.try_get::<_, Option<Value>>(index) {
            Ok(Some(value)) => value,
            _ => Value::Null,
        },
        Type::TIMESTAMP => match row.try_get::<_, Option<NaiveDateTime>>(index) {
            Ok(Some(value)) => json!(isoformat_naive(&value)),
            _ => Value::Null,
        },
        Type::TIMESTAMPTZ => match row.try_get::<_, Option<DateTime<Local>>>(index) {
            Ok(Some(value)) => json!(isoformat_local(&value)),
            _ => Value::Null,
        },
        Type::DATE => match row.try_get::<_, Option<NaiveDate>>(index) {
            Ok(Some(value)) => json!(value.format("%Y-%m-%d").to_string()),
            _ => Value::Null,
        },
        Type::BYTEA => match row.try_get::<_, Option<Vec<u8>>>(index) {
            Ok(Some(_)) => json!("[binary value omitted]"),
            _ => Value::Null,
        },
        _ => {
            if let Ok(Some(text)) = row.try_get::<_, Option<String>>(index) {
                json!(text)
            } else if let Ok(Some(number)) = row.try_get::<_, Option<i64>>(index) {
                json!(number)
            } else if let Ok(Some(number)) = row.try_get::<_, Option<f64>>(index) {
                float_json(number)
            } else if let Ok(Some(flag)) = row.try_get::<_, Option<bool>>(index) {
                json!(flag)
            } else {
                Value::Null
            }
        }
    }
}

pub fn select_rows(
    table: &str,
    columns: &[String],
    filters: &Map<String, Value>,
    limit: i64,
) -> Result<Value, PgError> {
    let mut client = connect(true)?;
    let mut tx = client
        .transaction()
        .map_err(|err| PgError::operational(err.to_string()))?;

    let described = table_columns(&mut tx, table)?;
    let available: HashMap<String, String> = described
        .iter()
        .map(|(name, udt, _)| (name.clone(), udt.clone()))
        .collect();

    if let Some(required) = required_filter(table) {
        if !filters.contains_key(required) {
            return Err(PgError::value(format!(
                "Table '{table}' requires an explicit '{required}' filter."
            )));
        }
        if table == "memories" {
            let requested = python_str(&filters[required]);
            let allowed_raw = envcfg::get("MEMORY_DB_SELECT_NAMESPACES")
                .unwrap_or_else(|| "shared_tech".to_string());
            let mut allowed: Vec<String> = allowed_raw
                .split(',')
                .map(|item| item.trim().to_string())
                .filter(|item| !item.is_empty())
                .collect();
            if !allowed.contains(&requested) {
                allowed.sort();
                return Err(PgError::value(format!(
                    "Namespace '{requested}' tidak diizinkan untuk db_select (allowlist: {}).",
                    python_list_repr(&allowed)
                )));
            }
            set_memory_namespace(&mut tx, &requested)?;
        } else if required == "tenant_id" {
            tx.query(
                "SELECT set_config('app.tenant_id', $1, true)",
                &[&python_str(&filters[required])],
            )
            .map_err(|err| PgError::operational(err.to_string()))?;
        }
    }

    if columns.is_empty() || columns.len() > MAX_SELECT_COLUMNS {
        return Err(PgError::value(format!(
            "Specify between 1 and {MAX_SELECT_COLUMNS} columns."
        )));
    }
    if columns.iter().any(|column| column == "*") {
        return Err(PgError::value(
            "Wildcard or invalid columns are not allowed; specify column names.",
        ));
    }
    let unique: std::collections::HashSet<&String> = columns.iter().collect();
    if unique.len() != columns.len() {
        return Err(PgError::value("Duplicate column names are not allowed."));
    }
    let mut invalid: Vec<String> = columns
        .iter()
        .filter(|column| !available.contains_key(column.as_str()) || is_sensitive(column))
        .cloned()
        .collect();
    if !invalid.is_empty() {
        invalid.sort_by_key(|name| columns.iter().position(|column| column == name));
        return Err(PgError::value(format!(
            "Unknown or restricted column(s): {}",
            invalid.join(", ")
        )));
    }
    if filters.len() > MAX_SELECT_COLUMNS {
        return Err(PgError::value(format!(
            "Filters must be an object with at most {MAX_SELECT_COLUMNS} entries."
        )));
    }
    for (column, value) in filters {
        let accessible = available.contains_key(column.as_str()) && !is_sensitive(column);
        let scalar = !matches!(value, Value::Array(_) | Value::Object(_));
        if !accessible || !scalar {
            return Err(PgError::value(
                "Filters must use accessible column names and scalar values.",
            ));
        }
    }
    if !(1..=MAX_SELECT_ROWS).contains(&limit) {
        return Err(PgError::value(format!(
            "limit must be an integer from 1 to {MAX_SELECT_ROWS}."
        )));
    }

    let selected: Vec<String> = columns
        .iter()
        .map(|column| {
            let udt = available
                .get(column.as_str())
                .map(String::as_str)
                .unwrap_or("text");
            select_expression(column, udt)
        })
        .collect();
    let mut clauses: Vec<String> = Vec::new();
    for (column, value) in filters {
        if value.is_null() {
            clauses.push(format!("\"{column}\" IS NULL"));
        } else {
            clauses.push(format!("\"{column}\" = {}", sql_literal(value)));
        }
    }
    let mut statement = format!("SELECT {} FROM \"public\".\"{table}\"", selected.join(", "));
    if !clauses.is_empty() {
        statement.push_str(" WHERE ");
        statement.push_str(&clauses.join(" AND "));
    }
    statement.push_str(&format!(" LIMIT {limit}"));

    let rows = tx
        .query(&statement, &[])
        .map_err(|err| PgError::operational(err.to_string()))?;
    let column_names: Vec<String> = selected
        .iter()
        .zip(columns.iter())
        .map(|(_, column)| column.clone())
        .collect();
    let mut out_rows = Vec::with_capacity(rows.len());
    for row in rows {
        let mut item = Map::new();
        for (index, name) in column_names.iter().enumerate() {
            item.insert(name.clone(), row_value_to_json(&row, index));
        }
        out_rows.push(Value::Object(item));
    }
    let result = json!({
        "table": table,
        "count": out_rows.len(),
        "limit": limit,
        "rows": out_rows,
    });
    if serde_json::to_string(&result).map(|s| s.len()).unwrap_or(0) > MAX_RESPONSE_BYTES {
        return Err(PgError::value(
            "Result exceeds 100 KB; reduce the limit or select fewer/narrower columns.",
        ));
    }
    Ok(result)
}

pub fn is_valid_memory_type(value: &str) -> bool {
    MEMORY_TYPES.contains(&value)
}
