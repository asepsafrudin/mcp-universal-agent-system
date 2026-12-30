//! Modul `knowledge` — port Rust server MCP Knowledge (5 tool: index, search,
//! reindex, forget, stats) mengikuti `servers/knowledge/`.

pub mod db;
pub mod embedding;
pub mod index;
pub mod namespace;
pub mod security;
pub mod tools;

use std::path::{Path, PathBuf};

use crate::modules::knowledge::namespace::NamespaceError;
use crate::paths::repo_root;

pub fn init() -> Result<(), String> {
    db::init_database().map_err(|err| err.to_string())
}

/// Resolusi root indeksasi + validasi sandbox dan batas manifest
/// (port `knowledge_index.resolve_root`).
pub fn resolve_root(project: &str, root: Option<&str>) -> (Option<PathBuf>, String) {
    let workspace = security::workspace_root();
    let registered = namespace::registered_root(Some(project));

    let resolved: Option<PathBuf> = match root.filter(|value| !value.is_empty()) {
        Some(explicit) => {
            let (path, code) = security::resolve_safe_path(explicit);
            let Some(path) = path else {
                return (None, code.to_string());
            };
            if !path.is_dir() {
                return (None, "ROOT_NOT_FOUND".to_string());
            }
            Some(path)
        }
        None => {
            if let Some(registered_root) = registered {
                let (path, code) = security::resolve_safe_path(&registered_root.to_string_lossy());
                let Some(path) = path else {
                    return (None, code.to_string());
                };
                if !path.is_dir() {
                    return (None, "ROOT_NOT_FOUND".to_string());
                }
                Some(path)
            } else {
                let candidates = [
                    workspace.join("workspace").join(project),
                    workspace.join(project),
                ];
                let mut found = None;
                for candidate in candidates {
                    let (path, _code) = security::resolve_safe_path(&candidate.to_string_lossy());
                    if let Some(path) = path
                        && path.is_dir()
                    {
                        found = Some(path);
                        break;
                    }
                }
                if found.is_none() {
                    return (None, "ROOT_NOT_FOUND".to_string());
                }
                found
            }
        }
    };

    let Some(resolved) = resolved else {
        return (None, "ROOT_NOT_FOUND".to_string());
    };
    if let Some(bound_error) = namespace::validate_root(Some(project), &resolved) {
        return (None, bound_error.to_string());
    }
    (Some(resolved), String::new())
}

pub fn _project_error(project: &str) -> NamespaceError {
    NamespaceError::new(
        "INVALID_PROJECT",
        format!("Nama project tidak valid: {project}"),
    )
}

pub fn _root_display(path: &Path) -> String {
    path.to_string_lossy().to_string()
}

pub fn _repo_root() -> PathBuf {
    repo_root()
}
