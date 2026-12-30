use std::env;
use std::path::PathBuf;

/// Root workspace MCP (`MCP_WORKSPACE_ROOT` atau hasil penelusuran ke atas).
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
