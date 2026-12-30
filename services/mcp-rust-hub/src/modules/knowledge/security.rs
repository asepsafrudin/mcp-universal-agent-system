//! Port terbatas `servers/security_primitives.py` yang dipakai knowledge:
//! `resolve_safe_path` (mode READ) dan `scrub_sensitive_data` untuk string.

use std::env;
use std::ffi::OsString;
use std::fs;
use std::path::{Component, Path, PathBuf};
use std::sync::LazyLock;

use regex::Regex;

use crate::paths::repo_root;

pub const REDACTED: &str = "<REDACTED>";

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

const SECRET_SUFFIXES: [&str; 4] = [".pem", ".key", ".p12", ".pfx"];

static ENV_NAME_RE: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^\.env($|\.)").expect("regex valid"));
static PEM_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?s)-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----")
        .expect("regex valid")
});
static URI_USERINFO_RE: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"(://[^/\s:@]+:)[^@\s/]+@").expect("regex valid"));
static KV_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r#"(?i)\b((?:api[_-]?key|token|password|passwd|secret)\s*[=:]\s*)([^\s,;\"']+)"#)
        .expect("regex valid")
});
static TOKEN_PATTERNS: LazyLock<Vec<Regex>> = LazyLock::new(|| {
    [
        r"AIza[0-9A-Za-z_\-]{20,}",
        r"AQ\.[0-9A-Za-z_\-]{20,}",
        r"ghp_[0-9A-Za-z]{20,}",
        r"github_pat_[0-9A-Za-z_]{20,}",
        r"sk-[0-9A-Za-z_\-]{16,}",
        r"\b\d{6,}:[0-9A-Za-z_\-]{30,}\b",
        r"eyJ[\w-]+\.[\w-]+\.[\w-]+",
        r"xox[abprs]-[\w-]{10,}",
        r"AKIA[0-9A-Z]{16}",
    ]
    .into_iter()
    .map(|pattern| Regex::new(pattern).expect("regex valid"))
    .collect()
});

pub fn workspace_root() -> PathBuf {
    if let Ok(raw) = env::var("MCP_WORKSPACE_ROOT")
        && !raw.trim().is_empty()
    {
        return resolve_path(Path::new(&raw));
    }
    resolve_path(&repo_root())
}

pub fn resolve_path(path: &Path) -> PathBuf {
    if let Ok(canonical) = fs::canonicalize(path) {
        return canonical;
    }
    let mut tail: Vec<OsString> = Vec::new();
    let mut current = path.to_path_buf();
    loop {
        if let Ok(canonical) = fs::canonicalize(&current) {
            let mut out = canonical;
            for part in tail.iter().rev() {
                out.push(part);
            }
            return out;
        }
        let parent = current.parent().map(Path::to_path_buf);
        let name = current.file_name().map(|value| value.to_os_string());
        match (parent, name) {
            (Some(parent), Some(name)) => {
                tail.push(name);
                current = parent;
            }
            _ => return path.to_path_buf(),
        }
    }
}

fn under(path: &Path, root: &Path) -> bool {
    path == root || path.starts_with(root)
}

fn absolute_or_raw(path_arg: &str) -> bool {
    Path::new(path_arg).is_absolute()
}

/// Kembalikan `(resolved, kode_error)`; kode kosong berarti sukses.
/// Hanya menerapkan aturan mode READ (cukup untuk root indeksasi knowledge).
pub fn resolve_safe_path(path_arg: &str) -> (Option<PathBuf>, &'static str) {
    if path_arg.trim().is_empty() {
        return (None, "EMPTY_PATH");
    }
    if path_arg.contains('\0') {
        return (None, "NUL_BYTE");
    }
    if !absolute_or_raw(path_arg) {
        return (None, "RELATIVE_PATH");
    }
    let resolved = resolve_path(Path::new(path_arg));

    for prefix in SYSTEM_PREFIXES {
        if under(&resolved, Path::new(prefix)) {
            return (None, "SYSTEM_PATH");
        }
    }

    let workspace = workspace_root();
    let tmp_root = PathBuf::from("/tmp");
    let allowed = [workspace.clone(), tmp_root];
    if !allowed.iter().any(|root| under(&resolved, root)) {
        return (None, "OUTSIDE_ALLOWED");
    }

    // SECRET_PATH — berlaku untuk semua mode.
    let parts: Vec<String> = resolved
        .components()
        .filter_map(|component| match component {
            Component::Normal(value) => Some(value.to_string_lossy().to_string()),
            _ => None,
        })
        .collect();
    let suffix = resolved
        .extension()
        .and_then(|ext| ext.to_str())
        .map(|ext| format!(".{ext}"))
        .unwrap_or_default();
    let filename = resolved
        .file_name()
        .and_then(|name| name.to_str())
        .unwrap_or("");
    if under(&resolved, &workspace.join("config").join("env"))
        || resolved == workspace.join("services").join("modular-mcp").join(".env")
        || parts.iter().any(|part| ENV_NAME_RE.is_match(part))
        || SECRET_SUFFIXES.contains(&suffix.as_str())
        || filename.starts_with("id_rsa")
        || filename.starts_with("id_ed25519")
        || resolved == workspace.join(".git").join("config")
    {
        return (None, "SECRET_PATH");
    }

    (Some(resolved), "")
}

pub fn scrub_sensitive_data(text: &str) -> String {
    let mut output = PEM_RE.replace_all(text, REDACTED).to_string();
    output = URI_USERINFO_RE
        .replace_all(&output, format!("${{1}}{REDACTED}@"))
        .to_string();
    for pattern in TOKEN_PATTERNS.iter() {
        output = pattern.replace_all(&output, REDACTED).to_string();
    }
    output = KV_RE
        .replace_all(&output, format!("${{1}}{REDACTED}"))
        .to_string();
    output
}
