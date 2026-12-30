//! Path guard modul `legal` — mendukung workspace, `/tmp`, serta root tambahan
//! OneDrive/Downloads untuk `legal_audit_dim_docx` dan `legal_compare_dim_versions`.

use std::path::{Path, PathBuf};

use crate::modules::core::pathguard::{
    SYSTEM_PREFIXES, resolve_strict_false, scrub_sensitive_data, workspace_root,
};

const EXTRA_ALLOWED_ROOTS: [&str; 2] = [
    "/mnt/c/Users/aseps/OneDrive",
    "/mnt/c/Users/aseps/Downloads",
];

fn under(path: &Path, root: &Path) -> bool {
    path == root || path.starts_with(root)
}

pub fn resolve_legal_read_path(path_arg: &str) -> Result<PathBuf, &'static str> {
    if path_arg.trim().is_empty() {
        return Err("EMPTY_PATH");
    }
    if path_arg.contains('\0') {
        return Err("NUL_BYTE");
    }
    if !path_arg.starts_with('/') {
        return Err("RELATIVE_PATH");
    }
    let resolved = resolve_strict_false(Path::new(path_arg));
    if SYSTEM_PREFIXES
        .iter()
        .any(|p| under(&resolved, Path::new(p)))
    {
        return Err("SYSTEM_PATH");
    }
    let ws = workspace_root();
    let tmp = PathBuf::from("/tmp");
    let mut allowed = vec![ws.clone(), tmp];
    for extra in EXTRA_ALLOWED_ROOTS {
        allowed.push(resolve_strict_false(Path::new(extra)));
    }
    if !allowed.iter().any(|r| under(&resolved, r)) {
        return Err("OUTSIDE_ALLOWED");
    }
    let name = resolved.file_name().and_then(|s| s.to_str()).unwrap_or("");
    let has_env = resolved.components().any(|c| {
        c.as_os_str()
            .to_str()
            .is_some_and(|s| s == ".env" || s.starts_with(".env."))
    });
    let has_secret_ext = resolved
        .extension()
        .and_then(|s| s.to_str())
        .is_some_and(|e| matches!(e, "pem" | "key" | "p12" | "pfx"));
    if under(&resolved, &ws.join("config").join("env"))
        || resolved == ws.join("services").join("modular-mcp").join(".env")
        || has_env
        || has_secret_ext
        || name.starts_with("id_rsa")
        || name.starts_with("id_ed25519")
        || resolved == ws.join(".git").join("config")
    {
        return Err("SECRET_PATH");
    }
    Ok(resolved)
}

pub fn scrub(text: &str) -> String {
    scrub_sensitive_data(text)
}
