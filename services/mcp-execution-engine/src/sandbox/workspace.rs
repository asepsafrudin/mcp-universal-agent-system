//! Per-run temporary workspace with automatic cleanup.

use std::path::{Path, PathBuf};

use uuid::Uuid;

/// A unique execution directory under `workspace_root`.
///
/// The directory is removed recursively when this guard is dropped — which
/// happens on **every** exit path: success, error, timeout, and cancellation
/// of the executor task. Cleanup is synchronous on purpose: it must still run
/// while the Tokio runtime is shutting down, where `tokio::fs` is unavailable.
#[derive(Debug)]
pub struct TempWorkspace {
    path: PathBuf,
}

impl TempWorkspace {
    /// Create `workspace_root/<uuid>/` and return the guard.
    pub async fn create(workspace_root: &Path) -> std::io::Result<Self> {
        tokio::fs::create_dir_all(workspace_root).await?;
        let path = workspace_root.join(Uuid::new_v4().simple().to_string());
        tokio::fs::create_dir(&path).await?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            tokio::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o700)).await?;
        }
        Ok(Self { path })
    }

    pub fn path(&self) -> &Path {
        &self.path
    }

    /// Write the program source inside the run directory and return its path.
    ///
    /// `file_name` is always one of our internal constants (`main.js`,
    /// `main.mjs`, `main.ts`, `main.mts`, `main.py`) — the debug assertion
    /// guards against future misuse with user-controlled names.
    pub async fn write_source(&self, file_name: &str, code: &str) -> std::io::Result<PathBuf> {
        debug_assert!(
            !file_name.contains(['/', '\\']),
            "source file name must be a plain file name"
        );
        let path = self.path.join(file_name);
        tokio::fs::write(&path, code).await?;
        Ok(path)
    }
}

impl Drop for TempWorkspace {
    fn drop(&mut self) {
        // Best-effort: a failure here must never mask the execution result.
        let _ = std::fs::remove_dir_all(&self.path);
    }
}
