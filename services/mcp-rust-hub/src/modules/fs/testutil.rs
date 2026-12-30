//! Helper test modul `fs` (hanya dikompilasi pada `cfg(test)`).

use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};

use crate::modules::fs::config::Config;

static COUNTER: AtomicUsize = AtomicUsize::new(0);

/// Direktori temp baru + `Config` yang hanya mengizinkan direktori itu.
pub fn test_config(tag: &str) -> (PathBuf, Config) {
    let n = COUNTER.fetch_add(1, Ordering::SeqCst);
    let dir = std::env::temp_dir().join(format!("mcp-hub-fs-{tag}-{}-{n}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(&dir).unwrap();
    let canonical = std::fs::canonicalize(&dir).unwrap();
    let config = Config {
        mcp_root: canonical.clone(),
        allowed_directories: vec![canonical.clone()],
        max_file_size_bytes: 10 * 1024 * 1024,
        git_timeout_seconds: 10,
        read_only: false,
        hindsight_url: None,
        hindsight_enabled: true,
        hindsight_timeout_seconds: 5.0,
    };
    (canonical, config)
}

/// Temp dir + config lalu tulis file di dalamnya; mengembalikan (dir, cfg, path).
pub fn test_config_with_file(tag: &str, name: &str, content: &str) -> (PathBuf, Config, PathBuf) {
    let (dir, cfg) = test_config(tag);
    let file = dir.join(name);
    if let Some(parent) = file.parent() {
        std::fs::create_dir_all(parent).unwrap();
    }
    std::fs::write(&file, content).unwrap();
    (dir, cfg, file)
}

pub fn path_str(path: &Path) -> String {
    path.to_string_lossy().into_owned()
}
