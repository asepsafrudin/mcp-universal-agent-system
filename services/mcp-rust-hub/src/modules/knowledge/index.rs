//! Port `servers/knowledge/tools/knowledge_index.py::run_index`.

use serde_json::{Value, json};

use crate::modules::knowledge::{db, embedding, namespace, resolve_root};

pub fn run_index(
    project: &str,
    root: Option<&str>,
    max_files: Option<i64>,
    force: bool,
    use_embeddings: bool,
) -> Value {
    let clean_project = match namespace::validate_project(Some(project)) {
        Ok(clean) => clean,
        Err(err) => {
            return json!({
                "success": false,
                "error": err.message,
                "error_code": err.code,
                "project": project,
            });
        }
    };

    let (resolved_root, root_error) = resolve_root(&clean_project, root);
    let Some(resolved_root) = resolved_root else {
        return json!({
            "success": false,
            "error": format!("Root indeksasi ditolak: {root_error}"),
            "error_code": root_error,
            "project": clean_project,
        });
    };

    let files = db::discover_files(&resolved_root.to_string_lossy(), max_files);
    let mut indexed = 0i64;
    let mut skipped = 0i64;
    let mut errors = 0i64;
    let mut total_chunks = 0i64;
    let mut chunks_without_embedding = 0i64;
    let mut details: Vec<Value> = Vec::new();

    for file_path in &files {
        let result = db::index_file(
            &clean_project,
            file_path,
            db::DEFAULT_CHUNK_SIZE,
            db::DEFAULT_CHUNK_OVERLAP,
            force,
            use_embeddings,
        );
        match result.get("status").and_then(Value::as_str) {
            Some("indexed") => {
                indexed += 1;
                total_chunks += result.get("chunks").and_then(Value::as_i64).unwrap_or(0);
                chunks_without_embedding += result
                    .get("embeddings_missing")
                    .and_then(Value::as_i64)
                    .unwrap_or(0);
            }
            Some("skipped") => skipped += 1,
            _ => errors += 1,
        }
        details.push(result);
    }

    let verification = if use_embeddings {
        db::get_connection()
            .ok()
            .and_then(|conn| db::get_stats(&conn, Some(&clean_project)).ok())
            .map(|stats| {
                let chunk_count = stats
                    .get("chunk_count")
                    .and_then(Value::as_i64)
                    .unwrap_or(0);
                let embedded_chunks = stats
                    .get("embedded_chunks")
                    .and_then(Value::as_i64)
                    .unwrap_or(0);
                json!({
                    "chunk_count": chunk_count,
                    "embedded_chunks": embedded_chunks,
                    "complete": chunk_count > 0 && embedded_chunks == chunk_count,
                })
            })
    } else {
        None
    };

    details.truncate(50);
    let embedding_model = if use_embeddings {
        Some(embedding::embedding_model())
    } else {
        None
    };

    json!({
        "success": true,
        "project": clean_project,
        "root": resolved_root.to_string_lossy(),
        "database": db::db_path().to_string_lossy(),
        "files_scanned": files.len(),
        "files_indexed": indexed,
        "files_skipped": skipped,
        "files_errors": errors,
        "total_chunks": total_chunks,
        "chunks_without_embedding": chunks_without_embedding,
        "embeddings_enabled": use_embeddings,
        "embedding_model": embedding_model,
        "verification": verification,
        "details": details,
    })
}
