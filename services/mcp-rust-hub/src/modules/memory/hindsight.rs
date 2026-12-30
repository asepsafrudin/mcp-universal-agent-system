//! Hindsight (Lapisan 4) untuk modul `memory` — porting `servers/memory/hindsight_engine.py`
//! dan `servers/octofs/hindsight.py` dari repo publik
//! `multiple-mcp-server-by-kimi@d522be9` ke `mcp-rust-hub`.
//!
//! Keputusan Gate 0 (Proposal 42 Fase D, 2026-12-30):
//! - **D1** backend SQLite terpisah `storage/admin_data/hindsight_v2.db` (override
//!   `MEMORY_HINDSIGHT_DB_PATH`); tidak menyentuh `memory_v2.db`/PostgreSQL.
//! - **D2** embedding 768-d (`nomic-embed-text`) disimpan `BLOB` f32 little-endian
//!   (crate `rusqlite` hub tidak memuat ekstensi `sqlite-vec`) + FTS5 `hindsight_fts`.
//! - **D5** metadata saja: task/action/outcome dipotong (300/300/400 karakter);
//!   refleksi hanya dipicu saat operasi gagal.
//!
//! Perbedaan yang disengaja dari referensi: bila embedding tidak tersedia (Ollama
//! gagal/timeout), learning tetap disimpan tanpa vektor (FTS tetap bisa mencari);
//! referensi Python menyimpan tanpa vektor hanya saat dimensi tidak cocok.

use std::path::{Path, PathBuf};
use std::time::Duration;

use chrono::{SecondsFormat, Utc};
use rusqlite::{Connection, OptionalExtension, params};
use serde_json::{Value, json};
use uuid::Uuid;

use crate::envcfg;
use crate::paths::repo_root;

const DEFAULT_EMBED_DIMENSION: usize = 768;
const DEFAULT_EMBED_MODEL: &str = "nomic-embed-text";
const DEFAULT_OLLAMA_ENDPOINT: &str = "http://localhost:11434";
const DEFAULT_EMBED_TIMEOUT_SECONDS: f64 = 10.0;
const MAX_EMBED_TIMEOUT_SECONDS: f64 = 60.0;
const MAX_TASK_CHARS: usize = 300;
const MAX_ACTION_CHARS: usize = 300;
const MAX_OUTCOME_CHARS: usize = 400;
const MAX_ERROR_CHARS: usize = 120;
const DEFAULT_MAX_ROWS: usize = 2000;
const DEFAULT_RETENTION_DAYS: i64 = 90;
const OUTCOME_KEYS: [&str; 5] = [
    "replacements",
    "lines_before",
    "lines_after",
    "hunks_applied",
    "bytes",
];

const SCHEMA_SQL: &str = "
CREATE TABLE IF NOT EXISTS hindsight_experiences (
    id               TEXT PRIMARY KEY,
    task_description TEXT NOT NULL,
    action_taken     TEXT NOT NULL,
    outcome          TEXT NOT NULL,
    success          INTEGER NOT NULL,
    created_at       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS hindsight_learnings (
    id                TEXT PRIMARY KEY,
    experience_id     TEXT NOT NULL,
    lesson            TEXT NOT NULL,
    advice_for_future TEXT NOT NULL,
    created_at        TEXT NOT NULL,
    embedding         BLOB,
    FOREIGN KEY(experience_id) REFERENCES hindsight_experiences(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_hindsight_experiences_created
    ON hindsight_experiences(created_at);
CREATE INDEX IF NOT EXISTS idx_hindsight_learnings_experience
    ON hindsight_learnings(experience_id);
CREATE VIRTUAL TABLE IF NOT EXISTS hindsight_fts USING fts5(
    learning_id UNINDEXED,
    lesson,
    advice_for_future
);
";

/// Path DB Hindsight terpisah (`MEMORY_HINDSIGHT_DB_PATH` → default hub).
pub fn db_path() -> PathBuf {
    envcfg::get("MEMORY_HINDSIGHT_DB_PATH")
        .map(|value| value.trim().to_string())
        .filter(|value| !value.is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(|| repo_root().join("storage/admin_data/hindsight_v2.db"))
}

fn connect(path: &Path) -> rusqlite::Result<Connection> {
    let conn = Connection::open(path)?;
    conn.busy_timeout(Duration::from_secs(5))?;
    conn.execute_batch("PRAGMA foreign_keys = ON;\nPRAGMA busy_timeout = 5000;")?;
    Ok(conn)
}

/// Buat tabel/index Hindsight secara idempoten; tidak menyentuh tabel lain.
fn ensure_schema(conn: &Connection) -> rusqlite::Result<()> {
    conn.execute_batch(SCHEMA_SQL)
}

fn now_iso() -> String {
    Utc::now().to_rfc3339_opts(SecondsFormat::Micros, true)
}

fn truncate(text: &str, limit: usize) -> String {
    let cleaned = text.split_whitespace().collect::<Vec<_>>().join(" ");
    if cleaned.chars().count() <= limit {
        return cleaned;
    }
    let head: String = cleaned.chars().take(limit.saturating_sub(3)).collect();
    format!("{head}...")
}

fn failure_guidance(tool: &str, error: &str) -> (String, String) {
    let lowered = error.to_lowercase();
    let (lesson, advice) = if lowered.contains("not found") {
        (
            format!("{tool} gagal karena teks target tidak ditemukan"),
            "Baca file dengan octofs_read lalu salin old_text persis (termasuk spasi dan indentasi) sebelum memanggil octofs_edit.".to_string(),
        )
    } else if lowered.contains("matched") && lowered.contains("times") {
        (
            format!("{tool} gagal karena old_text cocok lebih dari satu kali"),
            "Tambahkan konteks unik di sekitar old_text, atau set replace_all=True jika memang ingin mengganti semua kemunculan.".to_string(),
        )
    } else if lowered.contains("context mismatch") {
        (
            format!("{tool} gagal karena context line tidak cocok"),
            "Baca ulang file dengan octofs_read (isi file mungkin sudah berubah) lalu buat unified diff baru dari kondisi terbaru.".to_string(),
        )
    } else if lowered.contains("malformed hunk") {
        (
            format!("{tool} gagal karena format hunk tidak valid"),
            "Pastikan header hunk (@@ -a,b +c,d @@) dan jumlah baris context/+/- sesuai."
                .to_string(),
        )
    } else if lowered.contains("not allowed")
        || lowered.contains("traversal")
        || lowered.contains("unsafe")
    {
        (
            format!("{tool} ditolak oleh sandbox path"),
            "Pastikan path berada di dalam ALLOWED_DIRECTORIES/workspace root dan tidak mengandung '..'."
                .to_string(),
        )
    } else if lowered.contains("binary") || lowered.contains("utf-8") {
        (
            format!("{tool} gagal karena file bukan teks UTF-8"),
            "Gunakan octofs_read untuk memeriksa jenis file; jangan edit file biner dengan octofs_edit/octofs_patch."
                .to_string(),
        )
    } else {
        (
            format!("{tool} gagal: {}", truncate(error, MAX_ERROR_CHARS)),
            format!("Periksa pesan error {tool}, baca ulang file dengan octofs_read, lalu ulangi."),
        )
    };
    (lesson, advice)
}

fn render_value(value: &Value) -> String {
    match value {
        Value::String(text) => text.clone(),
        other => other.to_string(),
    }
}

fn build_records(
    tool: &str,
    path: &str,
    root: Option<&str>,
    result: &Value,
    action_taken: &str,
) -> (bool, String, String, String) {
    let success = result.get("status").and_then(Value::as_str) == Some("ok");
    let task = match root.filter(|value| !value.is_empty()) {
        Some(root) => format!("{tool} pada file {path} (root={root})"),
        None => format!("{tool} pada file {path}"),
    };
    let action = if action_taken.is_empty() {
        format!("{tool}({path})")
    } else {
        action_taken.to_string()
    };
    let outcome = if success {
        let details: Vec<String> = OUTCOME_KEYS
            .iter()
            .filter_map(|key| {
                let value = result.get(*key)?;
                if value.is_null() {
                    return None;
                }
                Some(format!("{key}={}", render_value(value)))
            })
            .collect();
        if details.is_empty() {
            "success".to_string()
        } else {
            format!("success: {}", details.join(", "))
        }
    } else {
        let error = result
            .get("error")
            .and_then(Value::as_str)
            .unwrap_or("unknown error");
        format!("error: {error}")
    };
    (
        success,
        truncate(&task, MAX_TASK_CHARS),
        truncate(&action, MAX_ACTION_CHARS),
        truncate(&outcome, MAX_OUTCOME_CHARS),
    )
}

fn store_experience(
    conn: &Connection,
    task_description: &str,
    action_taken: &str,
    outcome: &str,
    success: bool,
) -> rusqlite::Result<String> {
    let id = Uuid::new_v4().to_string();
    conn.execute(
        "INSERT INTO hindsight_experiences (id, task_description, action_taken, outcome, success, created_at)
         VALUES (?1, ?2, ?3, ?4, ?5, ?6)",
        params![
            id,
            task_description,
            action_taken,
            outcome,
            i64::from(success),
            now_iso()
        ],
    )?;
    Ok(id)
}

fn encode_embedding(values: &[f32]) -> Vec<u8> {
    let mut blob = Vec::with_capacity(values.len() * 4);
    for value in values {
        blob.extend_from_slice(&value.to_le_bytes());
    }
    blob
}

fn reflect_and_learn<F>(
    conn: &Connection,
    embed: &F,
    experience_id: &str,
    lesson: &str,
    advice: &str,
) -> Result<String, String>
where
    F: Fn(&str) -> Result<Vec<f32>, String>,
{
    let exists: Option<String> = conn
        .query_row(
            "SELECT id FROM hindsight_experiences WHERE id = ?1",
            params![experience_id],
            |row| row.get(0),
        )
        .optional()
        .map_err(|err| err.to_string())?;
    if exists.is_none() {
        return Err(format!("Experience {experience_id} not found"));
    }

    let expected = expected_dimension();
    let embedding = match embed(advice) {
        Ok(values) if values.len() == expected => Some(values),
        Ok(values) => {
            tracing::warn!(
                expected,
                got = values.len(),
                "hindsight_embedding_dimension_mismatch"
            );
            None
        }
        Err(err) => {
            tracing::warn!(error = %err, "hindsight_embedding_failed");
            None
        }
    };

    let learning_id = Uuid::new_v4().to_string();
    let blob = embedding.as_deref().map(encode_embedding);
    conn.execute(
        "INSERT INTO hindsight_learnings
            (id, experience_id, lesson, advice_for_future, created_at, embedding)
         VALUES (?1, ?2, ?3, ?4, ?5, ?6)",
        params![learning_id, experience_id, lesson, advice, now_iso(), blob],
    )
    .map_err(|err| err.to_string())?;
    conn.execute(
        "INSERT INTO hindsight_fts (learning_id, lesson, advice_for_future) VALUES (?1, ?2, ?3)",
        params![learning_id, lesson, advice],
    )
    .map_err(|err| err.to_string())?;
    Ok(learning_id)
}

/// Batas retensi Hindsight (Gate 0 D5): `HINDSIGHT_MAX_ROWS` (default 2000) dan
/// `HINDSIGHT_RETENTION_DAYS` (default 90); nilai `0` menonaktifkan batas tsb.
#[derive(Debug, Clone, Copy)]
struct RetentionPolicy {
    max_rows: usize,
    max_age_days: i64,
}

impl RetentionPolicy {
    fn from_env() -> Self {
        let max_rows = envcfg::get("HINDSIGHT_MAX_ROWS")
            .and_then(|value| value.trim().parse::<usize>().ok())
            .unwrap_or(DEFAULT_MAX_ROWS);
        let max_age_days = envcfg::get("HINDSIGHT_RETENTION_DAYS")
            .and_then(|value| value.trim().parse::<i64>().ok())
            .unwrap_or(DEFAULT_RETENTION_DAYS);
        Self {
            max_rows,
            max_age_days,
        }
    }
}

/// Hapus experience lebih tua dari `max_age_days` lalu sisakan `max_rows`
/// experience terbaru. Baris `hindsight_fts` dibersihkan manual; learning
/// terhapus via `ON DELETE CASCADE`.
fn prune(conn: &Connection, policy: RetentionPolicy) -> rusqlite::Result<usize> {
    let mut removed = 0;
    if policy.max_age_days > 0
        && let Some(age) = chrono::TimeDelta::try_days(policy.max_age_days)
    {
        let cutoff = (Utc::now() - age).to_rfc3339_opts(SecondsFormat::Micros, true);
        conn.execute(
            "DELETE FROM hindsight_fts WHERE learning_id IN (
                 SELECT l.id FROM hindsight_learnings l
                 JOIN hindsight_experiences e ON e.id = l.experience_id
                 WHERE e.created_at < ?1)",
            params![cutoff],
        )?;
        removed += conn.execute(
            "DELETE FROM hindsight_experiences WHERE created_at < ?1",
            params![cutoff],
        )?;
    }
    if policy.max_rows > 0 {
        let total: i64 =
            conn.query_row("SELECT COUNT(*) FROM hindsight_experiences", [], |row| {
                row.get(0)
            })?;
        let excess = total - policy.max_rows as i64;
        if excess > 0 {
            conn.execute(
                "DELETE FROM hindsight_fts WHERE learning_id IN (
                     SELECT l.id FROM hindsight_learnings l
                     WHERE l.experience_id IN (
                         SELECT id FROM hindsight_experiences
                         ORDER BY created_at ASC, id ASC
                         LIMIT ?1))",
                params![excess],
            )?;
            removed += conn.execute(
                "DELETE FROM hindsight_experiences WHERE id IN (
                     SELECT id FROM hindsight_experiences
                     ORDER BY created_at ASC, id ASC
                     LIMIT ?1)",
                params![excess],
            )?;
        }
    }
    Ok(removed)
}

fn retain_with<F>(conn: &Connection, payload: &Value, embed: &F) -> Value
where
    F: Fn(&str) -> Result<Vec<f32>, String>,
{
    retain_with_policy(conn, payload, embed, RetentionPolicy::from_env())
}

fn retain_with_policy<F>(
    conn: &Connection,
    payload: &Value,
    embed: &F,
    policy: RetentionPolicy,
) -> Value
where
    F: Fn(&str) -> Result<Vec<f32>, String>,
{
    if let Err(err) = ensure_schema(conn) {
        return json!({ "status": "error", "error": format!("hindsight schema: {err}") });
    }
    let tool = payload.get("tool").and_then(Value::as_str).unwrap_or("");
    let path = payload.get("path").and_then(Value::as_str).unwrap_or("");
    let root = payload.get("root").and_then(Value::as_str);
    let action_taken = payload
        .get("action_taken")
        .and_then(Value::as_str)
        .unwrap_or("");
    let empty = json!({});
    let result = payload
        .get("result")
        .filter(|value| value.is_object())
        .unwrap_or(&empty);
    let (success, task, action, outcome) = build_records(tool, path, root, result, action_taken);

    let experience_id = match store_experience(conn, &task, &action, &outcome, success) {
        Ok(id) => id,
        Err(err) => return json!({ "status": "error", "error": err.to_string() }),
    };

    let mut info = json!({ "status": "retained", "experience_id": experience_id });
    if !success {
        let error = result.get("error").and_then(Value::as_str).unwrap_or("");
        let (lesson, advice) = failure_guidance(tool, error);
        match reflect_and_learn(conn, embed, &experience_id, &lesson, &advice) {
            Ok(learning_id) => {
                info["learning_id"] = json!(learning_id);
                info["reflection"] = json!("learned");
            }
            Err(err) => {
                tracing::warn!(error = %err, "hindsight_reflect_failed");
                info["reflection"] = json!("failed");
            }
        }
    }
    if let Err(err) = prune(conn, policy) {
        tracing::warn!(error = %err, "hindsight_prune_failed");
    }
    info
}

/// Entry point route `POST /hindsight/experience` (dipanggil dalam thread blocking).
pub fn retain(payload: &Value) -> Value {
    let path = db_path();
    if let Some(parent) = path.parent()
        && let Err(err) = std::fs::create_dir_all(parent)
    {
        return json!({ "status": "error", "error": format!("hindsight db dir: {err}") });
    }
    let conn = match connect(&path) {
        Ok(conn) => conn,
        Err(err) => return json!({ "status": "error", "error": err.to_string() }),
    };
    retain_with(&conn, payload, &embed_text)
}

/// Pencarian advice internal berbasis FTS5 (belum diekspos sebagai tool — Gate 0 D6).
pub fn search_advice(conn: &Connection, query: &str, limit: usize) -> rusqlite::Result<Vec<Value>> {
    ensure_schema(conn)?;
    let trimmed = query.trim();
    if trimmed.is_empty() {
        return Ok(Vec::new());
    }
    let phrase = format!("\"{}\"", trimmed.replace('"', "\"\""));
    let mut statement = conn.prepare(
        "SELECT l.id, l.experience_id, l.lesson, l.advice_for_future, l.created_at
         FROM hindsight_fts
         JOIN hindsight_learnings l ON l.id = hindsight_fts.learning_id
         WHERE hindsight_fts MATCH ?1
         ORDER BY bm25(hindsight_fts)
         LIMIT ?2",
    )?;
    let rows = statement.query_map(params![phrase, limit as i64], |row| {
        Ok(json!({
            "id": row.get::<_, String>(0)?,
            "experience_id": row.get::<_, String>(1)?,
            "lesson": row.get::<_, String>(2)?,
            "advice": row.get::<_, String>(3)?,
            "created_at": row.get::<_, String>(4)?,
        }))
    })?;
    rows.collect()
}

fn expected_dimension() -> usize {
    envcfg::get("OLLAMA_EMBED_DIMENSION")
        .and_then(|value| value.trim().parse::<usize>().ok())
        .filter(|value| *value > 0)
        .unwrap_or(DEFAULT_EMBED_DIMENSION)
}

fn ollama_config() -> (String, String, f64) {
    let yaml = std::fs::read_to_string(repo_root().join("config/ollama.yaml")).ok();
    let doc = yaml
        .as_deref()
        .and_then(|raw| serde_yaml::from_str::<serde_yaml::Value>(raw).ok());
    let endpoint = envcfg::get("OLLAMA_ENDPOINT")
        .filter(|value| !value.trim().is_empty())
        .or_else(|| {
            doc.as_ref()
                .and_then(|value| value.get("ollama_endpoint"))
                .and_then(serde_yaml::Value::as_str)
                .map(str::to_string)
        })
        .unwrap_or_else(|| DEFAULT_OLLAMA_ENDPOINT.to_string());
    let model = envcfg::get("OLLAMA_EMBED_MODEL")
        .filter(|value| !value.trim().is_empty())
        .or_else(|| {
            doc.as_ref()
                .and_then(|value| value.get("default_model"))
                .and_then(serde_yaml::Value::as_str)
                .map(str::to_string)
        })
        .unwrap_or_else(|| DEFAULT_EMBED_MODEL.to_string());
    let timeout = envcfg::get("OLLAMA_EMBED_TIMEOUT")
        .and_then(|value| value.trim().parse::<f64>().ok())
        .or_else(|| {
            doc.as_ref()
                .and_then(|value| value.get("timeout_seconds"))
                .and_then(serde_yaml::Value::as_f64)
        })
        .unwrap_or(DEFAULT_EMBED_TIMEOUT_SECONDS)
        .clamp(0.5, MAX_EMBED_TIMEOUT_SECONDS);
    (endpoint.trim_end_matches('/').to_string(), model, timeout)
}

fn parse_embedding(items: &[Value]) -> Vec<f32> {
    items
        .iter()
        .filter_map(Value::as_f64)
        .map(|value| value as f32)
        .collect()
}

fn embed_text(text: &str) -> Result<Vec<f32>, String> {
    let (endpoint, model, timeout) = ollama_config();
    let client = reqwest::blocking::Client::builder()
        .timeout(Duration::from_secs_f64(timeout))
        .build()
        .map_err(|err| err.to_string())?;

    let response = client
        .post(format!("{endpoint}/api/embed"))
        .json(&json!({ "model": model, "input": text }))
        .send()
        .map_err(|err| err.to_string())?;
    if response.status() == reqwest::StatusCode::NOT_FOUND {
        let legacy = client
            .post(format!("{endpoint}/api/embeddings"))
            .json(&json!({ "model": model, "prompt": text }))
            .send()
            .map_err(|err| err.to_string())?;
        if !legacy.status().is_success() {
            return Err(format!(
                "ollama_embeddings_http_{}",
                legacy.status().as_u16()
            ));
        }
        let payload: Value = legacy.json().map_err(|err| err.to_string())?;
        if let Some(error) = payload.get("error").and_then(Value::as_str) {
            return Err(format!("ollama_embed_error: {error}"));
        }
        let items = payload
            .get("embedding")
            .and_then(Value::as_array)
            .ok_or_else(|| "ollama_embeddings_missing_embedding".to_string())?;
        return Ok(parse_embedding(items));
    }
    if !response.status().is_success() {
        return Err(format!("ollama_embed_http_{}", response.status().as_u16()));
    }
    let payload: Value = response.json().map_err(|err| err.to_string())?;
    if let Some(error) = payload.get("error").and_then(Value::as_str) {
        return Err(format!("ollama_embed_error: {error}"));
    }
    let items = payload
        .get("embeddings")
        .and_then(Value::as_array)
        .and_then(|batch| batch.first())
        .and_then(Value::as_array)
        .ok_or_else(|| "ollama_embed_missing_embeddings".to_string())?;
    Ok(parse_embedding(items))
}

#[cfg(test)]
mod tests {
    use super::*;

    fn temp_db_path(tag: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!(
            "mcp-hub-hindsight-{tag}-{}",
            Uuid::new_v4().simple()
        ));
        std::fs::create_dir_all(&dir).unwrap();
        dir.join("hindsight.sqlite")
    }

    fn fake_embedder(dim: usize) -> impl Fn(&str) -> Result<Vec<f32>, String> {
        move |_text: &str| Ok(vec![0.5_f32; dim])
    }

    #[test]
    fn truncate_collapses_whitespace_and_limits() {
        assert_eq!(truncate("  a   b\n c ", 50), "a b c");
        let long = "x".repeat(40);
        let cut = truncate(&long, 10);
        assert_eq!(cut.chars().count(), 10);
        assert!(cut.ends_with("..."));
    }

    #[test]
    fn failure_guidance_maps_known_errors() {
        let (lesson, advice) = failure_guidance("octofs_edit", "old_text matched 2 times");
        assert!(lesson.contains("lebih dari satu kali"), "{lesson}");
        assert!(advice.contains("replace_all"), "{advice}");

        let (lesson, advice) = failure_guidance("octofs_patch", "Context mismatch at line 3");
        assert!(lesson.contains("context line"), "{lesson}");
        assert!(advice.contains("unified diff"), "{advice}");

        let (lesson, _) = failure_guidance("octofs_edit", "Access to path not allowed");
        assert!(lesson.contains("sandbox"), "{lesson}");
    }

    #[test]
    fn build_records_success_and_failure() {
        let ok = json!({"status": "ok", "replacements": 1, "lines_before": 3, "lines_after": 3});
        let (success, task, action, outcome) =
            build_records("octofs_edit", "a.txt", Some("/tmp/x"), &ok, "edit a.txt");
        assert!(success);
        assert_eq!(task, "octofs_edit pada file a.txt (root=/tmp/x)");
        assert_eq!(action, "edit a.txt");
        assert_eq!(
            outcome,
            "success: replacements=1, lines_before=3, lines_after=3"
        );

        let err = json!({"status": "error", "error": "text Not found"});
        let (success, _, action, outcome) = build_records("octofs_edit", "b.txt", None, &err, "");
        assert!(!success);
        assert_eq!(action, "octofs_edit(b.txt)");
        assert_eq!(outcome, "error: text Not found");
    }

    #[test]
    fn retain_and_reflect_store_768d_embedding_and_searchable_lesson() {
        let path = temp_db_path("retain");
        let conn = connect(&path).unwrap();
        ensure_schema(&conn).unwrap();

        let ok = json!({
            "tool": "octofs_edit",
            "path": "a.txt",
            "root": "/tmp/x",
            "result": {"status": "ok", "replacements": 1, "lines_before": 2, "lines_after": 2},
            "action_taken": "edit a.txt: replace 4 chars with 4 chars (replace_all=False)"
        });
        let info = retain_with(&conn, &ok, &fake_embedder(768));
        assert_eq!(info["status"], "retained");
        assert!(info.get("experience_id").is_some());
        assert!(info.get("learning_id").is_none());

        let bad = json!({
            "tool": "octofs_edit",
            "path": "dup.txt",
            "result": {"status": "error", "error": "old_text matched 2 times"},
            "action_taken": ""
        });
        let info = retain_with(&conn, &bad, &fake_embedder(768));
        assert_eq!(info["status"], "retained");
        assert_eq!(info["reflection"], "learned");
        let learning_id = info["learning_id"].as_str().unwrap().to_string();

        let blob_len: i64 = conn
            .query_row(
                "SELECT length(embedding) FROM hindsight_learnings WHERE id = ?1",
                params![learning_id],
                |row| row.get(0),
            )
            .unwrap();
        assert_eq!(blob_len, (768 * 4) as i64);

        let hits = search_advice(&conn, "replace_all", 5).unwrap();
        assert_eq!(hits.len(), 1);
        assert_eq!(hits[0]["id"], learning_id);

        let experiences: i64 = conn
            .query_row("SELECT COUNT(*) FROM hindsight_experiences", [], |row| {
                row.get(0)
            })
            .unwrap();
        assert_eq!(experiences, 2);

        cleanup(&path);
    }

    #[test]
    fn reflect_with_dimension_mismatch_stores_learning_without_embedding() {
        let path = temp_db_path("dim-mismatch");
        let conn = connect(&path).unwrap();
        ensure_schema(&conn).unwrap();
        let bad = json!({
            "tool": "octofs_patch",
            "path": "a.txt",
            "result": {"status": "error", "error": "malformed hunk header"},
            "action_taken": ""
        });
        let info = retain_with(&conn, &bad, &fake_embedder(384));
        assert_eq!(info["reflection"], "learned");
        let blob: Option<Vec<u8>> = conn
            .query_row(
                "SELECT embedding FROM hindsight_learnings WHERE id = ?1",
                params![info["learning_id"].as_str().unwrap()],
                |row| row.get(0),
            )
            .unwrap();
        assert!(blob.is_none());
        cleanup(&path);
    }

    #[test]
    fn reflect_missing_experience_returns_reflection_failed() {
        let path = temp_db_path("missing");
        let conn = connect(&path).unwrap();
        ensure_schema(&conn).unwrap();
        let error = reflect_and_learn(&conn, &fake_embedder(768), "nope", "l", "a").unwrap_err();
        assert!(error.contains("Experience nope not found"), "{error}");
        cleanup(&path);
    }

    fn insert_experience(conn: &Connection, id: &str, created_at: &str) {
        conn.execute(
            "INSERT INTO hindsight_experiences (id, task_description, action_taken, outcome, success, created_at)
             VALUES (?1, 'task', 'action', 'outcome', 1, ?2)",
            params![id, created_at],
        )
        .unwrap();
    }

    fn insert_learning(conn: &Connection, id: &str, experience_id: &str) {
        conn.execute(
            "INSERT INTO hindsight_learnings (id, experience_id, lesson, advice_for_future, created_at)
             VALUES (?1, ?2, 'lesson', 'advice', ?3)",
            params![id, experience_id, now_iso()],
        )
        .unwrap();
        conn.execute(
            "INSERT INTO hindsight_fts (learning_id, lesson, advice_for_future) VALUES (?1, 'lesson', 'advice')",
            params![id],
        )
        .unwrap();
    }

    fn experience_ids(conn: &Connection) -> Vec<String> {
        conn.prepare("SELECT id FROM hindsight_experiences ORDER BY id")
            .unwrap()
            .query_map([], |row| row.get(0))
            .unwrap()
            .map(Result::unwrap)
            .collect()
    }

    fn count(conn: &Connection, table: &str) -> i64 {
        conn.query_row(&format!("SELECT COUNT(*) FROM {table}"), [], |row| {
            row.get(0)
        })
        .unwrap()
    }

    #[test]
    fn prune_removes_old_and_excess_rows_with_fts_cleanup() {
        let path = temp_db_path("prune");
        let conn = connect(&path).unwrap();
        ensure_schema(&conn).unwrap();

        let old = (Utc::now() - chrono::TimeDelta::try_days(200).unwrap())
            .to_rfc3339_opts(SecondsFormat::Micros, true);
        let recent1 = (Utc::now() - chrono::TimeDelta::try_days(2).unwrap())
            .to_rfc3339_opts(SecondsFormat::Micros, true);
        let recent2 = (Utc::now() - chrono::TimeDelta::try_days(1).unwrap())
            .to_rfc3339_opts(SecondsFormat::Micros, true);
        insert_experience(&conn, "e-old", &old);
        insert_learning(&conn, "l-old", "e-old");
        insert_experience(&conn, "e-r1", &recent1);
        insert_learning(&conn, "l-r1", "e-r1");
        insert_experience(&conn, "e-r2", &recent2);
        insert_learning(&conn, "l-r2", "e-r2");
        insert_experience(&conn, "e-new", &now_iso());
        insert_learning(&conn, "l-new", "e-new");

        let removed = prune(
            &conn,
            RetentionPolicy {
                max_rows: 0,
                max_age_days: 90,
            },
        )
        .unwrap();
        assert_eq!(removed, 1);
        assert_eq!(experience_ids(&conn), vec!["e-new", "e-r1", "e-r2"]);
        assert_eq!(count(&conn, "hindsight_learnings"), 3);
        assert_eq!(count(&conn, "hindsight_fts"), 3);

        let removed = prune(
            &conn,
            RetentionPolicy {
                max_rows: 2,
                max_age_days: 0,
            },
        )
        .unwrap();
        assert_eq!(removed, 1);
        assert_eq!(experience_ids(&conn), vec!["e-new", "e-r2"]);
        assert_eq!(count(&conn, "hindsight_learnings"), 2);
        assert_eq!(count(&conn, "hindsight_fts"), 2);

        assert_eq!(
            prune(
                &conn,
                RetentionPolicy {
                    max_rows: 0,
                    max_age_days: 0,
                }
            )
            .unwrap(),
            0
        );
        cleanup(&path);
    }

    #[test]
    fn retain_with_policy_prunes_excess_rows_including_learnings() {
        let path = temp_db_path("retain-prune");
        let conn = connect(&path).unwrap();
        ensure_schema(&conn).unwrap();
        let policy = RetentionPolicy {
            max_rows: 1,
            max_age_days: 0,
        };
        let bad = json!({
            "tool": "octofs_edit",
            "path": "a.txt",
            "result": {"status": "error", "error": "text not found"},
            "action_taken": ""
        });
        let first = retain_with_policy(&conn, &bad, &fake_embedder(768), policy);
        assert_eq!(first["reflection"], "learned");
        std::thread::sleep(Duration::from_millis(2));
        let second = retain_with_policy(&conn, &bad, &fake_embedder(768), policy);
        assert_eq!(second["reflection"], "learned");

        assert_eq!(
            experience_ids(&conn),
            vec![second["experience_id"].as_str().unwrap().to_string()]
        );
        assert_eq!(count(&conn, "hindsight_learnings"), 1);
        assert_eq!(count(&conn, "hindsight_fts"), 1);
        cleanup(&path);
    }

    fn cleanup(path: &Path) {
        if let Some(parent) = path.parent() {
            let _ = std::fs::remove_dir_all(parent);
        }
    }
}
