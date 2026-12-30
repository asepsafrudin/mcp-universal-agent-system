//! Port Rust `servers/knowledge/tools/database.py` (SQLite knowledge index).

use std::collections::{HashMap, HashSet};
use std::fs;
use std::io::Read;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;
use std::time::{Instant, SystemTime, UNIX_EPOCH};

use regex::Regex;
use rusqlite::types::Value as SqlValue;
use rusqlite::{Connection, OptionalExtension, params, params_from_iter};
use serde_json::{Map, Value, json};
use sha2::{Digest, Sha256};

use crate::modules::knowledge::{embedding, security};
use crate::paths::repo_root;

pub const DEFAULT_CHUNK_SIZE: usize = 1000;
pub const DEFAULT_CHUNK_OVERLAP: usize = 200;
pub const CHUNK_CONFIG_VERSION: u32 = 1;
pub const MAX_SEMANTIC_CANDIDATES: i64 = 20000;

pub const TEXT_EXTENSIONS: [&str; 21] = [
    ".md", ".txt", ".py", ".js", ".ts", ".tsx", ".jsx", ".json", ".yaml", ".yml", ".toml", ".ini",
    ".cfg", ".sh", ".bash", ".sql", ".html", ".css", ".xml", ".rst", ".csv",
];

const LEGACY_CONFIG_EXTENSIONS: [&str; 19] = [
    ".md", ".txt", ".py", ".js", ".ts", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".sh",
    ".bash", ".sql", ".html", ".css", ".xml", ".rst", ".csv",
];

const BUILD_ARTIFACT_DIRS: [&str; 9] = [
    "dist",
    "build",
    "out",
    "coverage",
    ".next",
    ".nuxt",
    ".turbo",
    ".svelte-kit",
    ".output",
];

const DEFAULT_EXCLUDE_BASE: [&str; 9] = [
    ".git",
    "__pycache__",
    ".venv",
    "node_modules",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".idea",
    ".vscode",
];

const MANDATORY_EXCLUDE_DIRS: [&str; 10] = [
    "config/env",
    "config/credentials",
    "config/local",
    "config/backups",
    "storage/admin_data",
    "storage/backups",
    "storage/librechat",
    "logs",
    ".ssh",
    ".gnupg",
];

static SECRET_FILE_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(
        r"(?i)^(?:\.env(?:$|\.)|id_rsa|id_ed25519|credentials\.json|token\.json|.*client_secret.*\.json|.*service[-_]?account.*\.json)$",
    )
    .expect("regex valid")
});
static SENSITIVE_NAME_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)(secret|credential|token|passwd|password|api[-_]?key|access[-_]?key)")
        .expect("regex valid")
});
static PARAGRAPH_SPLIT_RE: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"\n\s*\n").expect("regex valid"));
static WHITESPACE_SPLIT_RE: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"\s+").expect("regex valid"));

const KNOWLEDGE_CHUNKS_DDL: &str = r#"
CREATE TABLE IF NOT EXISTS knowledge_chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project TEXT NOT NULL,
    file_path TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    file_hash TEXT,
    char_count INTEGER DEFAULT 0,
    embedding BLOB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"#;

const INDEXED_FILES_DDL: &str = r#"
CREATE TABLE IF NOT EXISTS indexed_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project TEXT NOT NULL,
    file_path TEXT NOT NULL UNIQUE,
    file_hash TEXT NOT NULL,
    file_size INTEGER DEFAULT 0,
    chunk_count INTEGER DEFAULT 0,
    mtime REAL,
    chunk_config_hash TEXT,
    indexed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
"#;

const CHUNK_REQUIRED_COLUMNS: [&str; 10] = [
    "id",
    "project",
    "file_path",
    "chunk_index",
    "content",
    "file_hash",
    "char_count",
    "embedding",
    "created_at",
    "updated_at",
];

const INDEXED_FILE_REQUIRED_COLUMNS: [&str; 8] = [
    "id",
    "project",
    "file_path",
    "file_hash",
    "file_size",
    "chunk_count",
    "indexed_at",
    "updated_at",
];

const CHUNK_COPY_EXPRESSIONS: [(&str, &str); 9] = [
    ("project", "\"project\""),
    ("file_path", "\"file_path\""),
    ("file_hash", "\"file_hash\""),
    ("chunk_index", "COALESCE(\"chunk_index\", 0)"),
    ("content", "\"content\""),
    (
        "char_count",
        "COALESCE(NULLIF(\"char_count\", 0), LENGTH(\"content\"))",
    ),
    ("embedding", "\"embedding\""),
    ("created_at", "COALESCE(\"created_at\", CURRENT_TIMESTAMP)"),
    ("updated_at", "COALESCE(\"updated_at\", CURRENT_TIMESTAMP)"),
];

const INDEXED_FILE_COPY_EXPRESSIONS: [(&str, &str); 7] = [
    ("project", "\"project\""),
    ("file_path", "\"file_path\""),
    ("file_hash", "\"file_hash\""),
    ("file_size", "\"file_size\""),
    ("chunk_count", "\"chunk_count\""),
    ("indexed_at", "\"indexed_at\""),
    ("updated_at", "\"updated_at\""),
];

const CHUNK_DERIVED_EXPRESSIONS: [(&str, &str); 3] = [
    ("char_count", "LENGTH(\"content\")"),
    ("created_at", "CURRENT_TIMESTAMP"),
    ("updated_at", "CURRENT_TIMESTAMP"),
];

const INDEXED_FILE_DERIVED_EXPRESSIONS: [(&str, &str); 5] = [
    ("file_hash", "''"),
    ("file_size", "0"),
    ("chunk_count", "0"),
    ("indexed_at", "CURRENT_TIMESTAMP"),
    ("updated_at", "CURRENT_TIMESTAMP"),
];

pub fn db_path() -> PathBuf {
    std::env::var("KNOWLEDGE_DB_PATH")
        .ok()
        .filter(|value| !value.trim().is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(|| repo_root().join("storage/admin_data/knowledge_v2.db"))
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

#[derive(Clone, Debug)]
struct ColumnMeta {
    name: String,
    col_type: String,
    notnull: bool,
    dflt: Option<String>,
}

fn table_columns(conn: &Connection, table: &str) -> rusqlite::Result<Vec<ColumnMeta>> {
    let mut statement = conn.prepare(&format!("PRAGMA table_info(\"{table}\")"))?;
    let rows = statement.query_map([], |row| {
        Ok(ColumnMeta {
            name: row.get(1)?,
            col_type: row
                .get::<_, Option<String>>(2)?
                .unwrap_or_default()
                .to_uppercase(),
            notnull: row.get::<_, i64>(3)? != 0,
            dflt: row.get(4)?,
        })
    })?;
    let mut columns = Vec::new();
    for row in rows {
        columns.push(row?);
    }
    Ok(columns)
}

fn is_schema_compatible(
    conn: &Connection,
    table: &str,
    required: &[&str],
) -> rusqlite::Result<bool> {
    let columns = table_columns(conn, table)?;
    if columns.is_empty() {
        return Ok(true);
    }
    let names: HashSet<&str> = columns.iter().map(|column| column.name.as_str()).collect();
    if !required.iter().all(|name| names.contains(name)) {
        return Ok(false);
    }
    let Some(id_column) = columns.iter().find(|column| column.name == "id") else {
        return Ok(false);
    };
    if id_column.col_type != "INTEGER" {
        return Ok(false);
    }
    for column in &columns {
        if required.contains(&column.name.as_str()) {
            continue;
        }
        if column.notnull && column.dflt.is_none() {
            return Ok(false);
        }
    }
    Ok(true)
}

fn quarantine_table(conn: &Connection, table: &str) -> rusqlite::Result<String> {
    let epoch = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_secs())
        .unwrap_or(0);
    let archived = format!("{table}_legacy_{epoch}");
    conn.execute_batch(&format!("ALTER TABLE \"{table}\" RENAME TO \"{archived}\""))?;
    Ok(archived)
}

fn restore_quarantined_rows(
    conn: &Connection,
    archived: &str,
    target: &str,
    copy_expressions: &[(&str, &str)],
    essential_columns: &[&str],
    derived_expressions: &[(&str, &str)],
    ignore_conflicts: bool,
) -> rusqlite::Result<usize> {
    let columns: HashSet<String> = table_columns(conn, archived)?
        .into_iter()
        .map(|column| column.name)
        .collect();
    if !essential_columns
        .iter()
        .all(|column| columns.contains(*column))
    {
        return Ok(0);
    }

    let mut targets: Vec<String> = Vec::new();
    let mut selects: Vec<String> = Vec::new();
    for (column, expression) in copy_expressions {
        if columns.contains(*column) {
            targets.push((*column).to_string());
            selects.push((*expression).to_string());
        } else if let Some((_, derived)) =
            derived_expressions.iter().find(|(name, _)| name == column)
        {
            targets.push((*column).to_string());
            selects.push((*derived).to_string());
        }
    }
    if targets.is_empty() {
        return Ok(0);
    }
    let verb = if ignore_conflicts {
        "INSERT OR IGNORE"
    } else {
        "INSERT"
    };
    let sql = format!(
        "{verb} INTO \"{target}\" ({}) SELECT {} FROM \"{archived}\"",
        targets.join(", "),
        selects.join(", ")
    );
    conn.execute(&sql, [])
}

fn reconcile_legacy_schema(conn: &Connection) -> rusqlite::Result<()> {
    if !is_schema_compatible(conn, "knowledge_chunks", &CHUNK_REQUIRED_COLUMNS)? {
        let archived = quarantine_table(conn, "knowledge_chunks")?;
        conn.execute_batch(KNOWLEDGE_CHUNKS_DDL)?;
        restore_quarantined_rows(
            conn,
            &archived,
            "knowledge_chunks",
            &CHUNK_COPY_EXPRESSIONS,
            &["project", "file_path", "content"],
            &CHUNK_DERIVED_EXPRESSIONS,
            false,
        )?;
    }
    if !is_schema_compatible(conn, "indexed_files", &INDEXED_FILE_REQUIRED_COLUMNS)? {
        let archived = quarantine_table(conn, "indexed_files")?;
        conn.execute_batch(INDEXED_FILES_DDL)?;
        restore_quarantined_rows(
            conn,
            &archived,
            "indexed_files",
            &INDEXED_FILE_COPY_EXPRESSIONS,
            &["project", "file_path"],
            &INDEXED_FILE_DERIVED_EXPRESSIONS,
            true,
        )?;
    }
    Ok(())
}

fn ensure_column(
    conn: &Connection,
    table: &str,
    column: &str,
    ddl_type: &str,
) -> rusqlite::Result<bool> {
    let columns = table_columns(conn, table)?;
    if columns.is_empty() {
        return Ok(false);
    }
    if columns.iter().any(|item| item.name == column) {
        return Ok(false);
    }
    conn.execute_batch(&format!(
        "ALTER TABLE \"{table}\" ADD COLUMN \"{column}\" {ddl_type}"
    ))?;
    Ok(true)
}

pub fn init_database_with(path: &Path) -> rusqlite::Result<()> {
    let conn = connect_to(path)?;
    reconcile_legacy_schema(&conn)?;
    conn.execute_batch(KNOWLEDGE_CHUNKS_DDL)?;
    conn.execute_batch(INDEXED_FILES_DDL)?;
    ensure_column(&conn, "indexed_files", "mtime", "REAL")?;
    ensure_column(&conn, "indexed_files", "chunk_config_hash", "TEXT")?;
    conn.execute_batch(
        "CREATE INDEX IF NOT EXISTS idx_chunks_project ON knowledge_chunks(project);
         CREATE INDEX IF NOT EXISTS idx_chunks_file ON knowledge_chunks(file_path);
         CREATE INDEX IF NOT EXISTS idx_chunks_project_file ON knowledge_chunks(project, file_path);
         CREATE INDEX IF NOT EXISTS idx_files_project ON indexed_files(project);
         CREATE INDEX IF NOT EXISTS idx_files_path ON indexed_files(file_path);",
    )?;
    Ok(())
}

pub fn init_database() -> rusqlite::Result<()> {
    init_database_with(&db_path())
}

// --- Pengecualian path & redaksi -------------------------------------------

pub fn is_secret_path(file_path: &str) -> bool {
    let path = Path::new(file_path);
    let posix = file_path;
    for excluded in MANDATORY_EXCLUDE_DIRS {
        if posix.contains(&format!("/{excluded}/")) || posix.ends_with(&format!("/{excluded}")) {
            return true;
        }
    }
    let filename = path
        .file_name()
        .and_then(|name| name.to_str())
        .unwrap_or("");
    if SECRET_FILE_RE.is_match(filename) {
        return true;
    }
    let suffix = path
        .extension()
        .and_then(|ext| ext.to_str())
        .map(|ext| format!(".{}", ext.to_lowercase()))
        .unwrap_or_default();
    !matches!(suffix.as_str(), ".md" | ".rst" | ".txt") && SENSITIVE_NAME_RE.is_match(filename)
}

fn default_excludes() -> Vec<String> {
    DEFAULT_EXCLUDE_BASE
        .iter()
        .chain(BUILD_ARTIFACT_DIRS.iter())
        .map(|value| value.to_string())
        .collect()
}

fn is_excluded(path: &Path, root: &Path, excludes: &[String]) -> bool {
    if is_secret_path(&path.to_string_lossy()) {
        return true;
    }
    let relative = path.strip_prefix(root).unwrap_or(path);
    let relative_posix = relative.to_string_lossy();
    for excluded in MANDATORY_EXCLUDE_DIRS {
        if relative_posix == excluded || relative_posix.starts_with(&format!("{excluded}/")) {
            return true;
        }
    }
    for component in relative.components() {
        if let std::path::Component::Normal(part) = component
            && excludes
                .iter()
                .any(|excluded| excluded == &part.to_string_lossy())
        {
            return true;
        }
    }
    false
}

fn collect_files(root: &Path, out: &mut Vec<PathBuf>) {
    let Ok(entries) = fs::read_dir(root) else {
        return;
    };
    let mut paths: Vec<PathBuf> = entries
        .filter_map(|entry| entry.ok().map(|e| e.path()))
        .collect();
    paths.sort();
    for path in paths {
        let Ok(meta) = fs::metadata(&path) else {
            continue;
        };
        if meta.is_dir() {
            collect_files(&path, out);
        } else if meta.is_file() {
            out.push(path);
        }
    }
}

fn suffix_lower(path: &Path) -> String {
    path.extension()
        .and_then(|ext| ext.to_str())
        .map(|ext| format!(".{}", ext.to_lowercase()))
        .unwrap_or_default()
}

pub fn discover_files(root: &str, max_files: Option<i64>) -> Vec<String> {
    let root_path = security::resolve_path(Path::new(root));
    if !root_path.is_dir() {
        return Vec::new();
    }
    let excludes = default_excludes();
    let mut all_files = Vec::new();
    collect_files(&root_path, &mut all_files);
    all_files.sort();

    let mut files = Vec::new();
    for path in all_files {
        if let Some(limit) = max_files
            && files.len() as i64 >= limit
        {
            break;
        }
        if !path.is_file() {
            continue;
        }
        if !TEXT_EXTENSIONS.contains(&suffix_lower(&path).as_str()) {
            continue;
        }
        if is_excluded(&path, &root_path, &excludes) {
            continue;
        }
        files.push(path.to_string_lossy().to_string());
    }
    files
}

// --- Hashing & chunking ----------------------------------------------------

pub fn compute_file_hash(path: &str) -> String {
    let Ok(mut file) = fs::File::open(path) else {
        return String::new();
    };
    let mut hasher = Sha256::new();
    let mut buffer = [0u8; 65536];
    loop {
        match file.read(&mut buffer) {
            Ok(0) => break,
            Ok(read) => hasher.update(&buffer[..read]),
            Err(_) => return String::new(),
        }
    }
    format!("{:x}", hasher.finalize())
}

fn sha256_hex_prefix(payload: &str) -> String {
    let mut hasher = Sha256::new();
    hasher.update(payload.as_bytes());
    let digest = format!("{:x}", hasher.finalize());
    digest.chars().take(16).collect()
}

pub fn chunk_config_hash(chunk_size: usize, overlap: usize) -> String {
    sha256_hex_prefix(&format!(
        "v{CHUNK_CONFIG_VERSION}|size={chunk_size}|overlap={overlap}"
    ))
}

fn legacy_config_hash(chunk_size: usize, overlap: usize) -> String {
    let mut extensions: Vec<&str> = LEGACY_CONFIG_EXTENSIONS.to_vec();
    extensions.sort_unstable();
    let payload = format!(
        "v{CHUNK_CONFIG_VERSION}|size={chunk_size}|overlap={overlap}|ext={}",
        extensions.join(",")
    );
    sha256_hex_prefix(&payload)
}

fn is_config_compatible(stored: Option<&str>, chunk_size: usize, overlap: usize) -> bool {
    match stored {
        None => (chunk_size, overlap) == (DEFAULT_CHUNK_SIZE, DEFAULT_CHUNK_OVERLAP),
        Some(hash) => {
            hash == chunk_config_hash(chunk_size, overlap)
                || hash == legacy_config_hash(chunk_size, overlap)
        }
    }
}

pub fn chunk_text(text: &str, chunk_size: usize, overlap: usize) -> Vec<String> {
    if text.is_empty() {
        return Vec::new();
    }
    if text.chars().count() <= chunk_size {
        return vec![text.to_string()];
    }

    let mut chunks: Vec<String> = Vec::new();
    let mut current = String::new();
    for raw_para in PARAGRAPH_SPLIT_RE.split(text) {
        let para = raw_para.trim();
        if para.is_empty() {
            continue;
        }
        let para_len = para.chars().count();
        if para_len > chunk_size {
            if !current.is_empty() {
                chunks.push(current.clone());
                current.clear();
            }
            let para_chars: Vec<char> = para.chars().collect();
            let mut start = 0usize;
            let step = chunk_size.saturating_sub(overlap).max(1);
            while start < para_chars.len() {
                let end = (start + chunk_size).min(para_chars.len());
                chunks.push(para_chars[start..end].iter().collect());
                start += step;
            }
            continue;
        }
        let current_len = current.chars().count();
        if current_len + para_len + 2 <= chunk_size {
            if current.is_empty() {
                current = para.to_string();
            } else {
                current.push_str("\n\n");
                current.push_str(para);
            }
        } else {
            if !current.is_empty() {
                chunks.push(current.clone());
            }
            let tail = if current.is_empty() {
                String::new()
            } else if overlap == 0 {
                current.clone()
            } else {
                let chars: Vec<char> = current.chars().collect();
                let start = chars.len().saturating_sub(overlap);
                chars[start..].iter().collect()
            };
            if !tail.is_empty() {
                current = format!("{tail}\n\n{para}").trim().to_string();
            } else {
                current = para.to_string();
            }
        }
    }
    if !current.is_empty() {
        chunks.push(current);
    }
    chunks
}

pub fn serialize_embedding(embedding: &[f32]) -> Vec<u8> {
    let mut bytes = Vec::with_capacity(embedding.len() * 4);
    for value in embedding {
        bytes.extend_from_slice(&value.to_le_bytes());
    }
    bytes
}

pub fn deserialize_embedding(data: &[u8]) -> Vec<f32> {
    data.chunks(4)
        .filter(|chunk| chunk.len() == 4)
        .map(|chunk| f32::from_le_bytes([chunk[0], chunk[1], chunk[2], chunk[3]]))
        .collect()
}

fn round_to(value: f64, digits: i32) -> f64 {
    // Python `round()` memakai ties-to-even; samakan agar skor hybrid identik.
    let factor = 10f64.powi(digits);
    (value * factor).round_ties_even() / factor
}

fn round4(value: f64) -> f64 {
    round_to(value, 4)
}

// --- Indexing --------------------------------------------------------------

fn error_result(file_path: &str, error: &str) -> Value {
    json!({"file": file_path, "status": "error", "error": error})
}

pub fn index_file(
    project: &str,
    file_path: &str,
    chunk_size: usize,
    overlap: usize,
    force: bool,
    use_embeddings: bool,
) -> Value {
    if is_secret_path(file_path) {
        return json!({"file": file_path, "status": "skipped", "reason": "secret_path"});
    }

    let started_at = Instant::now();
    let config_hash = chunk_config_hash(chunk_size, overlap);
    let file_hash = compute_file_hash(file_path);
    let hashed_at = Instant::now();
    if file_hash.is_empty() {
        return error_result(file_path, "cannot hash file");
    }

    let mut conn = match get_connection() {
        Ok(conn) => conn,
        Err(err) => return error_result(file_path, &err.to_string()),
    };

    let row: Result<Option<(String, String, Option<String>)>, rusqlite::Error> = conn
        .query_row(
            "SELECT project, file_hash, chunk_config_hash FROM indexed_files WHERE file_path = ?1",
            params![file_path],
            |row| Ok((row.get(0)?, row.get(1)?, row.get(2)?)),
        )
        .optional();

    let row = match row {
        Ok(row) => row,
        Err(err) => return error_result(file_path, &err.to_string()),
    };

    if let Some((owner, _, _)) = &row
        && owner != project
    {
        return json!({
            "file": file_path,
            "status": "skipped",
            "reason": "path_collision",
            "owner": owner,
        });
    }

    if !force
        && let Some((_, stored_hash, stored_config)) = &row
        && stored_hash == &file_hash
        && is_config_compatible(stored_config.as_deref(), chunk_size, overlap)
    {
        return json!({"file": file_path, "status": "skipped", "reason": "unchanged"});
    }

    let change = match &row {
        None => "new",
        Some((_, stored_hash, _)) => {
            if stored_hash != &file_hash {
                "changed"
            } else {
                "forced"
            }
        }
    };

    let content = match fs::read_to_string(file_path) {
        Ok(content) => {
            let normalized = content.replace("\r\n", "\n").replace('\r', "\n");
            security::scrub_sensitive_data(&normalized)
        }
        Err(_) => return error_result(file_path, "unreadable"),
    };
    let read_at = Instant::now();

    let chunks = chunk_text(&content, chunk_size, overlap);
    let chunked_at = Instant::now();

    let vectors: Vec<Option<Vec<f32>>> = if use_embeddings && !chunks.is_empty() {
        match embedding::get_embeddings(&chunks) {
            Ok(vectors) if vectors.len() == chunks.len() => vectors
                .into_iter()
                .map(|vector| {
                    if vector.is_empty() {
                        None
                    } else {
                        Some(vector)
                    }
                })
                .collect(),
            _ => vec![None; chunks.len()],
        }
    } else {
        vec![None; chunks.len()]
    };
    let embedded_at = Instant::now();

    let file_size = fs::metadata(file_path).map(|meta| meta.len()).unwrap_or(0) as i64;
    let file_mtime = fs::metadata(file_path)
        .ok()
        .and_then(|meta| meta.modified().ok())
        .and_then(|modified| modified.duration_since(UNIX_EPOCH).ok())
        .map(|duration| duration.as_secs_f64())
        .unwrap_or(0.0);

    let write_result: Result<(), rusqlite::Error> = (|| {
        let tx = conn.transaction()?;
        tx.execute(
            "DELETE FROM knowledge_chunks WHERE project = ?1 AND file_path = ?2",
            params![project, file_path],
        )?;
        for (index, chunk) in chunks.iter().enumerate() {
            let blob: Option<Vec<u8>> = vectors
                .get(index)
                .and_then(|vector| vector.as_ref())
                .map(|vector| serialize_embedding(vector));
            tx.execute(
                "INSERT INTO knowledge_chunks
                    (project, file_path, chunk_index, content, file_hash, char_count, embedding)
                 VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7)",
                params![
                    project,
                    file_path,
                    index as i64,
                    chunk,
                    file_hash,
                    chunk.chars().count() as i64,
                    blob
                ],
            )?;
        }
        tx.execute(
            "INSERT INTO indexed_files
                (project, file_path, file_hash, file_size, chunk_count, mtime, chunk_config_hash)
             VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7)
             ON CONFLICT(file_path) DO UPDATE SET
                project = excluded.project,
                file_hash = excluded.file_hash,
                file_size = excluded.file_size,
                chunk_count = excluded.chunk_count,
                mtime = excluded.mtime,
                chunk_config_hash = excluded.chunk_config_hash,
                updated_at = CURRENT_TIMESTAMP",
            params![
                project,
                file_path,
                file_hash,
                file_size,
                chunks.len() as i64,
                file_mtime,
                config_hash
            ],
        )?;
        tx.commit()
    })();

    if let Err(err) = write_result {
        return error_result(file_path, &err.to_string());
    }
    let written_at = Instant::now();

    let embeddings_missing = vectors.iter().filter(|vector| vector.is_none()).count();
    json!({
        "file": file_path,
        "status": "indexed",
        "change": change,
        "chunks": chunks.len(),
        "embeddings_missing": embeddings_missing,
        "hash": file_hash,
        "chunk_config_hash": config_hash,
        "mtime": file_mtime,
        "timings": {
            "hash": round4((hashed_at - started_at).as_secs_f64()),
            "read": round4((read_at - hashed_at).as_secs_f64()),
            "chunk": round4((chunked_at - read_at).as_secs_f64()),
            "embed": round4((embedded_at - chunked_at).as_secs_f64()),
            "write": round4((written_at - embedded_at).as_secs_f64()),
        },
    })
}

// --- Search ----------------------------------------------------------------

pub fn cosine_similarity(left: &[f32], right: &[f32]) -> f64 {
    if left.is_empty() || right.is_empty() || left.len() != right.len() {
        return 0.0;
    }
    let mut dot = 0.0f64;
    let mut norm_left = 0.0f64;
    let mut norm_right = 0.0f64;
    for (a, b) in left.iter().zip(right.iter()) {
        let a = *a as f64;
        let b = *b as f64;
        dot += a * b;
        norm_left += a * a;
        norm_right += b * b;
    }
    if norm_left == 0.0 || norm_right == 0.0 {
        return 0.0;
    }
    dot / (norm_left.sqrt() * norm_right.sqrt())
}

fn keyword_candidates(
    conn: &Connection,
    query: &str,
    project: Option<&str>,
    fetch_limit: i64,
) -> Result<Vec<Value>, String> {
    let trimmed = query.trim();
    let mut terms: Vec<String> = WHITESPACE_SPLIT_RE
        .split(trimmed)
        .filter(|term| !term.is_empty() && term.chars().count() > 2)
        .map(str::to_string)
        .collect();
    if terms.is_empty() && !trimmed.is_empty() {
        terms.push(trimmed.to_string());
    }

    let mut clauses = Vec::new();
    let mut binds: Vec<SqlValue> = Vec::new();
    for term in &terms {
        clauses.push("(content LIKE ? OR file_path LIKE ?)");
        let pattern = format!("%{term}%");
        binds.push(SqlValue::Text(pattern.clone()));
        binds.push(SqlValue::Text(pattern));
    }
    let where_clause = if clauses.is_empty() {
        "1=1".to_string()
    } else {
        clauses.join(" AND ")
    };
    let mut sql = format!(
        "SELECT project, file_path, chunk_index, content, char_count, (embedding IS NOT NULL) AS has_embedding
         FROM knowledge_chunks WHERE {where_clause}"
    );
    if let Some(project) = project {
        sql.push_str(" AND project = ?");
        binds.push(SqlValue::Text(project.to_string()));
    }
    sql.push_str(" LIMIT ?");
    binds.push(SqlValue::Integer(fetch_limit.max(1)));

    let mut statement = conn.prepare(&sql).map_err(|err| err.to_string())?;
    let mut rows = statement
        .query(params_from_iter(binds.iter()))
        .map_err(|err| err.to_string())?;
    let lowered_terms: Vec<String> = terms.iter().map(|term| term.to_lowercase()).collect();
    let mut candidates = Vec::new();
    while let Some(row) = rows.next().map_err(|err| err.to_string())? {
        let content: String = row.get(3).map_err(|err| err.to_string())?;
        let content_lower = content.to_lowercase();
        let keyword_score: i64 = lowered_terms
            .iter()
            .map(|term| content_lower.matches(term.as_str()).count() as i64)
            .sum();
        let mut item = Map::new();
        item.insert(
            "project".into(),
            json!(row.get::<_, String>(0).map_err(|err| err.to_string())?),
        );
        item.insert(
            "file_path".into(),
            json!(row.get::<_, String>(1).map_err(|err| err.to_string())?),
        );
        item.insert(
            "chunk_index".into(),
            json!(row.get::<_, i64>(2).map_err(|err| err.to_string())?),
        );
        item.insert("content".into(), json!(content));
        item.insert(
            "char_count".into(),
            json!(
                row.get::<_, Option<i64>>(4)
                    .map_err(|err| err.to_string())?
                    .unwrap_or(0)
            ),
        );
        item.insert(
            "has_embedding".into(),
            json!(row.get::<_, i64>(5).map_err(|err| err.to_string())?),
        );
        item.insert("keyword_score".into(), json!(keyword_score));
        candidates.push(Value::Object(item));
    }
    Ok(candidates)
}

fn vector_candidates(
    conn: &Connection,
    query: &str,
    project: Option<&str>,
    limit: i64,
) -> Result<(Vec<Value>, Option<String>), String> {
    let mut sql = String::from(
        "SELECT project, file_path, chunk_index, content, char_count, embedding
         FROM knowledge_chunks WHERE embedding IS NOT NULL",
    );
    let mut binds: Vec<SqlValue> = Vec::new();
    if let Some(project) = project {
        sql.push_str(" AND project = ?");
        binds.push(SqlValue::Text(project.to_string()));
    }
    sql.push_str(" ORDER BY id DESC LIMIT ?");
    binds.push(SqlValue::Integer(MAX_SEMANTIC_CANDIDATES));

    let mut statement = conn.prepare(&sql).map_err(|err| err.to_string())?;
    let mut rows = statement
        .query(params_from_iter(binds.iter()))
        .map_err(|err| err.to_string())?;
    let mut raw_rows: Vec<(String, String, i64, String, i64, Vec<u8>)> = Vec::new();
    while let Some(row) = rows.next().map_err(|err| err.to_string())? {
        let blob: Option<Vec<u8>> = row.get(5).map_err(|err| err.to_string())?;
        let Some(blob) = blob else {
            continue;
        };
        raw_rows.push((
            row.get::<_, String>(0).map_err(|err| err.to_string())?,
            row.get::<_, String>(1).map_err(|err| err.to_string())?,
            row.get::<_, i64>(2).map_err(|err| err.to_string())?,
            row.get::<_, String>(3).map_err(|err| err.to_string())?,
            row.get::<_, Option<i64>>(4)
                .map_err(|err| err.to_string())?
                .unwrap_or(0),
            blob,
        ));
    }
    if raw_rows.is_empty() {
        return Ok((Vec::new(), Some("no_embeddings".to_string())));
    }

    let Some(query_vector) = embedding::get_embedding(query) else {
        return Ok((Vec::new(), Some("query_embedding_unavailable".to_string())));
    };

    let mut scored: Vec<(f64, Value)> = Vec::new();
    for (project_name, file_path, chunk_index, content, char_count, blob) in raw_rows {
        let vector = deserialize_embedding(&blob);
        let score = round_to(cosine_similarity(&query_vector, &vector), 6);
        let mut item = Map::new();
        item.insert("project".into(), json!(project_name));
        item.insert("file_path".into(), json!(file_path));
        item.insert("chunk_index".into(), json!(chunk_index));
        item.insert("content".into(), json!(content));
        item.insert("char_count".into(), json!(char_count));
        item.insert("has_embedding".into(), json!(1));
        item.insert("vector_score".into(), json!(score));
        scored.push((score, Value::Object(item)));
    }
    scored.sort_by(|a, b| b.0.partial_cmp(&a.0).unwrap_or(std::cmp::Ordering::Equal));
    let take = (limit * 4).max(1) as usize;
    Ok((
        scored
            .into_iter()
            .take(take)
            .map(|(_, item)| item)
            .collect(),
        None,
    ))
}

type CandidateKey = (String, String, i64);

pub fn search_chunks(
    conn: &Connection,
    query: &str,
    project: Option<&str>,
    limit: i64,
    mode: Option<&str>,
) -> Result<Value, String> {
    let requested_raw = mode.unwrap_or("hybrid").trim().to_lowercase();
    let requested = if matches!(requested_raw.as_str(), "keyword" | "semantic" | "hybrid") {
        requested_raw
    } else {
        "hybrid".to_string()
    };
    let mut need_keyword = matches!(requested.as_str(), "keyword" | "hybrid");
    let mut degraded_reason: Option<String> = None;
    let mut vector_items: Vec<Value> = Vec::new();
    if matches!(requested.as_str(), "semantic" | "hybrid") {
        let (items, reason) = vector_candidates(conn, query, project, limit)?;
        vector_items = items;
        degraded_reason = reason;
        if requested == "semantic" && degraded_reason.is_some() {
            need_keyword = true;
        }
    }
    let keyword_items = if need_keyword {
        keyword_candidates(conn, query, project, limit * 8)?
    } else {
        Vec::new()
    };

    let effective =
        if matches!(requested.as_str(), "semantic" | "hybrid") && degraded_reason.is_some() {
            "keyword"
        } else {
            requested.as_str()
        };

    let mut merged: Vec<Value> = Vec::new();
    let mut index: HashMap<CandidateKey, usize> = HashMap::new();
    for item in keyword_items {
        let key: CandidateKey = (
            item.get("project")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string(),
            item.get("file_path")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string(),
            item.get("chunk_index").and_then(Value::as_i64).unwrap_or(0),
        );
        let mut entry = item;
        entry["vector_score"] = json!(0.0);
        index.insert(key, merged.len());
        merged.push(entry);
    }
    for item in vector_items {
        let key: CandidateKey = (
            item.get("project")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string(),
            item.get("file_path")
                .and_then(Value::as_str)
                .unwrap_or("")
                .to_string(),
            item.get("chunk_index").and_then(Value::as_i64).unwrap_or(0),
        );
        if let Some(&position) = index.get(&key) {
            if let Some(entry) = merged[position].as_object_mut() {
                entry.insert("vector_score".into(), item["vector_score"].clone());
                entry.insert("has_embedding".into(), json!(1));
            }
        } else {
            let mut entry = item;
            entry["keyword_score"] = json!(0);
            index.insert(key, merged.len());
            merged.push(entry);
        }
    }

    let max_keyword = merged
        .iter()
        .map(|item| {
            item.get("keyword_score")
                .and_then(Value::as_f64)
                .unwrap_or(0.0)
        })
        .fold(0.0f64, f64::max);

    let mut scored: Vec<(f64, i64, Value)> = Vec::new();
    for item in merged {
        let keyword_score = item
            .get("keyword_score")
            .and_then(Value::as_f64)
            .unwrap_or(0.0);
        let vector_score = item
            .get("vector_score")
            .and_then(Value::as_f64)
            .unwrap_or(0.0);
        let keyword_norm = if max_keyword != 0.0 {
            keyword_score / max_keyword
        } else {
            0.0
        };
        let score = match effective {
            "keyword" => keyword_score,
            "semantic" => vector_score,
            _ => round_to(0.5 * keyword_norm + 0.5 * vector_score.max(0.0), 6),
        };
        if score <= 0.0 {
            continue;
        }
        let chunk_index = item.get("chunk_index").and_then(Value::as_i64).unwrap_or(0);
        let mut entry = match item {
            Value::Object(map) => map,
            _ => Map::new(),
        };
        entry.insert("score".into(), json!(score));
        entry.insert("keyword_score".into(), json!(keyword_score));
        entry.insert("vector_score".into(), json!(vector_score));
        entry.entry("has_embedding".to_string()).or_insert(json!(0));
        scored.push((score, chunk_index, Value::Object(entry)));
    }

    scored.sort_by(|a, b| {
        b.0.partial_cmp(&a.0)
            .unwrap_or(std::cmp::Ordering::Equal)
            .then_with(|| a.1.cmp(&b.1))
    });
    let take = limit.max(0) as usize;
    let results: Vec<Value> = scored
        .into_iter()
        .take(take)
        .map(|(_, _, item)| item)
        .collect();

    Ok(json!({
        "success": true,
        "results": results,
        "total": results.len(),
        "limit": limit,
        "mode": requested,
        "mode_effective": effective,
        "degraded_reason": degraded_reason,
        "query": query,
    }))
}

pub fn get_stats(conn: &Connection, project: Option<&str>) -> Result<Value, String> {
    let (chunk_count, file_count, total_chars, embedded, projects): (
        i64,
        i64,
        i64,
        i64,
        Vec<String>,
    ) = if let Some(project) = project.filter(|value| !value.is_empty()) {
        let chunk_count: i64 = conn
            .query_row(
                "SELECT COUNT(*) FROM knowledge_chunks WHERE project = ?1",
                params![project],
                |row| row.get(0),
            )
            .map_err(|err| err.to_string())?;
        let file_count: i64 = conn
            .query_row(
                "SELECT COUNT(*) FROM indexed_files WHERE project = ?1",
                params![project],
                |row| row.get(0),
            )
            .map_err(|err| err.to_string())?;
        let total_chars: i64 = conn
            .query_row(
                "SELECT COALESCE(SUM(char_count), 0) FROM knowledge_chunks WHERE project = ?1",
                params![project],
                |row| row.get(0),
            )
            .map_err(|err| err.to_string())?;
        let embedded: i64 = conn
                .query_row(
                    "SELECT COUNT(*) FROM knowledge_chunks WHERE project = ?1 AND embedding IS NOT NULL",
                    params![project],
                    |row| row.get(0),
                )
                .map_err(|err| err.to_string())?;
        (
            chunk_count,
            file_count,
            total_chars,
            embedded,
            vec![project.to_string()],
        )
    } else {
        let chunk_count: i64 = conn
            .query_row("SELECT COUNT(*) FROM knowledge_chunks", [], |row| {
                row.get(0)
            })
            .map_err(|err| err.to_string())?;
        let file_count: i64 = conn
            .query_row("SELECT COUNT(*) FROM indexed_files", [], |row| row.get(0))
            .map_err(|err| err.to_string())?;
        let total_chars: i64 = conn
            .query_row(
                "SELECT COALESCE(SUM(char_count), 0) FROM knowledge_chunks",
                [],
                |row| row.get(0),
            )
            .map_err(|err| err.to_string())?;
        let embedded: i64 = conn
            .query_row(
                "SELECT COUNT(*) FROM knowledge_chunks WHERE embedding IS NOT NULL",
                [],
                |row| row.get(0),
            )
            .map_err(|err| err.to_string())?;
        let mut stmt = conn
            .prepare("SELECT DISTINCT project FROM knowledge_chunks")
            .map_err(|err| err.to_string())?;
        let rows = stmt
            .query_map([], |row| row.get::<_, String>(0))
            .map_err(|err| err.to_string())?;
        let mut projects = Vec::new();
        for row in rows {
            projects.push(row.map_err(|err| err.to_string())?);
        }
        (chunk_count, file_count, total_chars, embedded, projects)
    };

    Ok(json!({
        "success": true,
        "project": project,
        "projects": projects,
        "chunk_count": chunk_count,
        "file_count": file_count,
        "total_chars": total_chars,
        "embedded_chunks": embedded,
    }))
}

pub fn forget_project(conn: &Connection, project: &str) -> Result<Value, String> {
    let deleted_chunks = conn
        .execute(
            "DELETE FROM knowledge_chunks WHERE project = ?1",
            params![project],
        )
        .map_err(|err| err.to_string())?;
    let deleted_files = conn
        .execute(
            "DELETE FROM indexed_files WHERE project = ?1",
            params![project],
        )
        .map_err(|err| err.to_string())?;
    Ok(json!({
        "success": true,
        "project": project,
        "deleted_chunks": deleted_chunks,
        "deleted_files": deleted_files,
    }))
}
