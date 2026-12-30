//! Path guard modul `document` — paritas `servers/document/tools/path_guard.py`
//! dan `servers/security_primitives.py` (`resolve_safe_path`, AccessMode.READ).

use std::path::{Component, Path, PathBuf};

use crate::modules::document::config::env_or;
use crate::paths::repo_root;

/// `SUPPORTED_DOC_EXTENSIONS` terurut (Python `sorted(set)`).
pub const SUPPORTED_DOC_EXTENSIONS: [&str; 8] = [
    ".bmp", ".jpeg", ".jpg", ".pdf", ".png", ".tif", ".tiff", ".webp",
];

const SUPPORTED_REPR: &str = "['.bmp', '.jpeg', '.jpg', '.pdf', '.png', '.tif', '.tiff', '.webp']";

const SYSTEM_PREFIXES: [&str; 10] = [
    "/etc",
    "/root",
    "/proc",
    "/sys",
    "/dev",
    "/boot",
    "/bin",
    "/sbin",
    "/usr/bin",
    "/usr/sbin",
];

/// `pathlib.Path(path).suffix` (case dipertahankan).
pub fn py_suffix(path: &str) -> String {
    let name = path.rsplit('/').next().unwrap_or("");
    match name.rfind('.') {
        Some(idx) if idx > 0 && idx < name.len() - 1 => name[idx..].to_string(),
        _ => String::new(),
    }
}

fn under(path: &Path, root: &Path) -> bool {
    path == root || path.starts_with(root)
}

/// Resolusi ala `Path.resolve(strict=False)`: normalisasi `.`/`..` dan ikuti
/// symlink yang ada (termasuk dangling link) tanpa mewajibkan target ada.
fn resolve_strict_false(path: &Path) -> PathBuf {
    resolve_inner(path, 0)
}

fn resolve_inner(path: &Path, depth: usize) -> PathBuf {
    if depth > 40 {
        return lexical_normalize(path);
    }
    let mut out = PathBuf::from("/");
    for comp in path.components() {
        match comp {
            Component::RootDir | Component::Prefix(_) => out = PathBuf::from("/"),
            Component::CurDir => {}
            Component::ParentDir => {
                out.pop();
            }
            Component::Normal(name) => {
                let candidate = out.join(name);
                match std::fs::symlink_metadata(&candidate) {
                    Ok(meta) if meta.file_type().is_symlink() => {
                        if let Ok(target) = std::fs::read_link(&candidate) {
                            let combined = if target.is_absolute() {
                                target
                            } else {
                                out.join(target)
                            };
                            out = resolve_inner(&combined, depth + 1);
                        } else {
                            out = candidate;
                        }
                    }
                    _ => out = candidate,
                }
            }
        }
    }
    out
}

fn lexical_normalize(path: &Path) -> PathBuf {
    let mut out = PathBuf::from("/");
    for comp in path.components() {
        match comp {
            Component::RootDir | Component::Prefix(_) => out = PathBuf::from("/"),
            Component::CurDir => {}
            Component::ParentDir => {
                out.pop();
            }
            Component::Normal(name) => out.push(name),
        }
    }
    out
}

fn workspace_root() -> PathBuf {
    let raw = env_or("MCP_WORKSPACE_ROOT", &repo_root().to_string_lossy());
    resolve_strict_false(Path::new(&raw))
}

/// `resolve_safe_path(path_arg, AccessMode.READ)` (None = ditolak).
pub fn resolve_safe_path_read(path_arg: &str) -> Option<PathBuf> {
    if path_arg.trim().is_empty() {
        return None;
    }
    if path_arg.contains('\0') {
        return None;
    }
    if !path_arg.starts_with('/') {
        return None;
    }
    let resolved = resolve_strict_false(Path::new(path_arg));

    if SYSTEM_PREFIXES
        .iter()
        .any(|prefix| under(&resolved, Path::new(prefix)))
    {
        return None;
    }

    let ws = workspace_root();
    let allowed_roots: [PathBuf; 2] = [ws.clone(), PathBuf::from("/tmp")];
    if !allowed_roots.iter().any(|root| under(&resolved, root)) {
        return None;
    }

    // SECRET_PATH — berlaku untuk semua mode.
    let under_config_env = under(&resolved, &ws.join("config").join("env"));
    let modular_env = resolved == ws.join("services").join("modular-mcp").join(".env");
    let env_component = resolved
        .components()
        .filter_map(|c| match c {
            Component::Normal(name) => Some(name.to_string_lossy().into_owned()),
            _ => None,
        })
        .any(|name| name == ".env" || name.starts_with(".env."));
    let suffix = match resolved.file_name() {
        Some(_) => py_suffix(&resolved.to_string_lossy()),
        None => String::new(),
    };
    let secret_suffix = matches!(suffix.as_str(), ".pem" | ".key" | ".p12" | ".pfx");
    let name = resolved
        .file_name()
        .map(|n| n.to_string_lossy().into_owned())
        .unwrap_or_default();
    let id_key = name.starts_with("id_rsa") || name.starts_with("id_ed25519");
    let git_config = resolved == ws.join(".git").join("config");

    if under_config_env || modular_env || env_component || secret_suffix || id_key || git_config {
        return None;
    }

    Some(resolved)
}

/// Paritas `is_safe_path` di `path_guard.py`.
pub fn is_safe_path(path_arg: &str) -> bool {
    if path_arg.trim().is_empty() {
        return false;
    }
    let stripped = path_arg.trim();
    if !stripped.starts_with('/') {
        return false;
    }
    resolve_safe_path_read(stripped).is_some()
}

/// Paritas `validate_extension` (case-insensitive).
pub fn validate_extension(path_arg: &str) -> (bool, String) {
    let ext = py_suffix(path_arg).to_lowercase();
    if SUPPORTED_DOC_EXTENSIONS.contains(&ext.as_str()) {
        (true, String::new())
    } else {
        (
            false,
            format!("Extension '{ext}' not supported. Allowed: {SUPPORTED_REPR}"),
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn suffix_matches_python_pathlib() {
        assert_eq!(py_suffix("a.pdf"), ".pdf");
        assert_eq!(py_suffix("a.PDF"), ".PDF");
        assert_eq!(py_suffix("a."), "");
        assert_eq!(py_suffix("a..b"), ".b");
        assert_eq!(py_suffix(".bashrc"), "");
        assert_eq!(py_suffix("dir.x/file"), "");
        assert_eq!(py_suffix("foo.tar.gz"), ".gz");
        assert_eq!(py_suffix("x"), "");
    }

    #[test]
    fn validate_extension_message() {
        let (ok, err) = validate_extension("/tmp/a.png");
        assert!(ok, "{err}");
        let (ok, err) = validate_extension("/tmp/a.txt");
        assert!(!ok);
        assert_eq!(
            err,
            "Extension '.txt' not supported. Allowed: ['.bmp', '.jpeg', '.jpg', '.pdf', '.png', '.tif', '.tiff', '.webp']"
        );
    }

    #[test]
    fn rejects_outside_system_relative_and_secrets() {
        assert!(!is_safe_path("relative.pdf"));
        assert!(!is_safe_path(""));
        assert!(!is_safe_path("/etc/hostname"));
        assert!(!is_safe_path("/root/x.pdf"));
        assert!(is_safe_path("/tmp/poc-document-test.pdf"));
        let repo = repo_root();
        assert!(is_safe_path(
            &repo
                .join("storage/documents/sample_analisis_hukum.pdf")
                .to_string_lossy()
        ));
        assert!(!is_safe_path(
            &repo.join("config/env/.env.core").to_string_lossy()
        ));
        assert!(!is_safe_path(
            &repo.join("storage/secret.pem").to_string_lossy()
        ));
    }
}
