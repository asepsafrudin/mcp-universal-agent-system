//! Konfigurasi modul `fs` (env-driven, paritas `config.rs` rust-fs-mcp).

use std::path::PathBuf;
use std::sync::atomic::{AtomicBool, Ordering};

use crate::envcfg;
use crate::paths::repo_root;

static FORCE_READ_ONLY: AtomicBool = AtomicBool::new(false);

/// Dipanggil `main` bila flag `--read-only` diberikan.
pub fn set_read_only(flag: bool) {
    FORCE_READ_ONLY.store(flag, Ordering::SeqCst);
}

#[derive(Debug, Clone)]
pub struct Config {
    pub mcp_root: PathBuf,
    pub allowed_directories: Vec<PathBuf>,
    pub max_file_size_bytes: u64,
    pub git_timeout_seconds: u64,
    pub read_only: bool,
    /// Hook best-effort Hindsight (`FS_MCP_HINDSIGHT_URL` menuju route modul memory).
    pub hindsight_url: Option<String>,
    pub hindsight_enabled: bool,
    pub hindsight_timeout_seconds: f64,
}

pub fn load() -> Config {
    let root = repo_root();

    let mcp_root = envcfg::get("MCP_ROOT")
        .filter(|value| !value.trim().is_empty())
        .map(PathBuf::from)
        .unwrap_or(root.clone());

    let allowed_directories = envcfg::get("ALLOWED_DIRECTORIES")
        .filter(|value| !value.trim().is_empty())
        .map(|raw| parse_allowed(&raw))
        .unwrap_or_else(|| {
            vec![
                root.to_string_lossy().into_owned(),
                "/home/aseps/Workspace".to_string(),
                "/tmp".to_string(),
            ]
        });

    let max_file_size_mb: u64 = envcfg::get("MAX_FILE_SIZE_MB")
        .and_then(|value| value.trim().parse().ok())
        .unwrap_or(10);

    let git_timeout_seconds: u64 = envcfg::get("OCTOFS_GIT_TIMEOUT_SECONDS")
        .and_then(|value| value.trim().parse().ok())
        .unwrap_or(15);

    let read_only = FORCE_READ_ONLY.load(Ordering::SeqCst)
        || envcfg::truthy("FS_MODULE_READ_ONLY", &["1", "true", "yes", "on"])
        || envcfg::truthy("FS_MCP_READ_ONLY", &["1", "true", "yes", "on"]);

    let hindsight_url = envcfg::get("FS_MCP_HINDSIGHT_URL")
        .map(|value| value.trim().to_string())
        .filter(|value| !value.is_empty());
    let hindsight_enabled = envcfg::get("FS_MCP_HINDSIGHT_ENABLED")
        .or_else(|| envcfg::get("OCTOFS_HINDSIGHT_ENABLED"))
        .map(|value| {
            !matches!(
                value.trim().to_ascii_lowercase().as_str(),
                "0" | "false" | "no" | "off"
            )
        })
        .unwrap_or(true);
    let hindsight_timeout_seconds = envcfg::get("FS_MCP_HINDSIGHT_TIMEOUT_SECONDS")
        .or_else(|| envcfg::get("OCTOFS_HINDSIGHT_TIMEOUT_SECONDS"))
        .and_then(|value| value.trim().parse::<f64>().ok())
        .filter(|value| value.is_finite() && *value > 0.0)
        .unwrap_or(5.0);

    Config {
        mcp_root,
        allowed_directories: allowed_directories.into_iter().map(PathBuf::from).collect(),
        max_file_size_bytes: max_file_size_mb * 1024 * 1024,
        git_timeout_seconds,
        read_only,
        hindsight_url,
        hindsight_enabled,
        hindsight_timeout_seconds,
    }
}

/// `ALLOWED_DIRECTORIES` dibaca sebagai JSON list; fallback CSV.
fn parse_allowed(raw: &str) -> Vec<String> {
    if let Ok(list) = serde_json::from_str::<Vec<String>>(raw) {
        return list;
    }
    raw.split(',')
        .map(|part| part.trim().to_string())
        .filter(|part| !part.is_empty())
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parse_allowed_json_list() {
        let parsed = parse_allowed("[\"/home/aseps/MCP\",\"/tmp\"]");
        assert_eq!(parsed, vec!["/home/aseps/MCP", "/tmp"]);
    }

    #[test]
    fn parse_allowed_comma_fallback() {
        let parsed = parse_allowed("/a, /b ,,");
        assert_eq!(parsed, vec!["/a", "/b"]);
    }
}
