//! Primitif keamanan path, redaksi secret, dan koersi tipe untuk modul `core`.
//! Paritas `servers/security_primitives.py` dan `servers/core/tools/path_security.py`.

use std::path::{Component, Path, PathBuf};
use std::sync::OnceLock;

use regex::Regex;
use serde_json::{Map, Value, json};

use crate::paths::repo_root;

pub const SYSTEM_PREFIXES: [&str; 10] = [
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
const CACHE_DIR_NAMES: [&str; 6] = [
    "__pycache__",
    ".pytest_cache",
    ".cache",
    "tmp",
    ".ruff_cache",
    ".mypy_cache",
];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum AccessMode {
    Read,
    Write,
    Delete,
}

pub fn workspace_root() -> PathBuf {
    let raw = std::env::var("MCP_WORKSPACE_ROOT")
        .ok()
        .filter(|v| !v.trim().is_empty())
        .unwrap_or_else(|| repo_root().to_string_lossy().into_owned());
    resolve_strict_false(Path::new(&raw))
}

fn under(path: &Path, root: &Path) -> bool {
    path == root || path.starts_with(root)
}

/// Resolusi ala `Path.resolve(strict=False)` (ikuti symlink yang ada tanpa mewajibkan target ada).
pub fn resolve_strict_false(path: &Path) -> PathBuf {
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

fn is_env_component(name: &str) -> bool {
    name == ".env" || name.starts_with(".env.")
}

fn has_secret_suffix(path: &Path) -> bool {
    let Some(ext) = path.extension().and_then(|s| s.to_str()) else {
        return false;
    };
    let dot_ext = format!(".{ext}");
    SECRET_SUFFIXES.contains(&dot_ext.as_str())
}

pub fn resolve_safe_path(path_arg: &str, mode: AccessMode) -> Result<PathBuf, &'static str> {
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
    let tmp_root = PathBuf::from("/tmp");
    let allowed_roots = [&ws, &tmp_root];
    if !allowed_roots.iter().any(|r| under(&resolved, r)) {
        return Err("OUTSIDE_ALLOWED");
    }

    let file_name = resolved.file_name().and_then(|s| s.to_str()).unwrap_or("");
    let has_env_part = resolved
        .components()
        .filter_map(|c| match c {
            Component::Normal(s) => s.to_str(),
            _ => None,
        })
        .any(is_env_component);

    if under(&resolved, &ws.join("config").join("env"))
        || resolved == ws.join("services").join("modular-mcp").join(".env")
        || has_env_part
        || has_secret_suffix(&resolved)
        || file_name.starts_with("id_rsa")
        || file_name.starts_with("id_ed25519")
        || resolved == ws.join(".git").join("config")
    {
        return Err("SECRET_PATH");
    }

    if matches!(mode, AccessMode::Write | AccessMode::Delete) {
        let has_ltm_snapshots = resolved.components().any(|c| match c {
            Component::Normal(s) => s.to_str() == Some("ltm_snapshots"),
            _ => false,
        });
        if under(&resolved, &ws.join(".git"))
            || under(&resolved, &ws.join(".venv"))
            || under(&resolved, &ws.join("storage").join("admin_data"))
            || has_ltm_snapshots
        {
            return Err("PROTECTED_PATH");
        }
    }

    if mode == AccessMode::Delete && (resolved == ws || resolved == tmp_root) {
        return Err("ROOT_PATH");
    }

    Ok(resolved)
}

pub fn is_safe_path(path_arg: &str, mode: AccessMode) -> bool {
    resolve_safe_path(path_arg, mode).is_ok()
}

pub fn is_recursive_delete_allowed(resolved: &Path) -> bool {
    let tmp_root = Path::new("/tmp");
    if resolved == tmp_root {
        return false;
    }
    if resolved.starts_with(tmp_root) {
        return true;
    }
    resolved
        .file_name()
        .and_then(|s| s.to_str())
        .is_some_and(|name| CACHE_DIR_NAMES.contains(&name))
}

// --- Redaksi secret ----------------------------------------------------------

const REDACTED: &str = "***REDACTED***";

fn pem_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| {
        Regex::new(r"(?s)-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----")
            .expect("pem regex")
    })
}

fn uri_userinfo_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(r"(://[^/\s:@]+:)[^@\s/]+@").expect("uri userinfo regex"))
}

fn kv_re() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| {
        Regex::new(r#"(?i)\b((?:api[_-]?key|token|password|passwd|secret)\s*[=:]\s*)([^\s,;"']+)"#)
            .expect("kv regex")
    })
}

fn token_patterns() -> &'static [Regex] {
    static PATS: OnceLock<Vec<Regex>> = OnceLock::new();
    PATS.get_or_init(|| {
        vec![
            Regex::new(r"AIza[0-9A-Za-z_\-]{20,}").expect("aiza"),
            Regex::new(r"AQ\.[0-9A-Za-z_\-]{20,}").expect("aq"),
            Regex::new(r"ghp_[0-9A-Za-z]{20,}").expect("ghp"),
            Regex::new(r"github_pat_[0-9A-Za-z_]{20,}").expect("gh_pat"),
            Regex::new(r"sk-[0-9A-Za-z_\-]{16,}").expect("sk"),
            Regex::new(r"\b\d{6,}:[0-9A-Za-z_\-]{30,}\b").expect("tg"),
            Regex::new(r"eyJ[\w-]+\.[\w-]+\.[\w-]+").expect("jwt"),
            Regex::new(r"xox[abprs]-[\w-]{10,}").expect("slack"),
            Regex::new(r"AKIA[0-9A-Z]{16}").expect("akia"),
        ]
    })
}

pub fn scrub_sensitive_data(input: &str) -> String {
    let mut text = pem_re().replace_all(input, REDACTED).into_owned();
    text = uri_userinfo_re()
        .replace_all(&text, format!("$1{REDACTED}@"))
        .into_owned();
    for pat in token_patterns() {
        text = pat.replace_all(&text, REDACTED).into_owned();
    }
    text = kv_re()
        .replace_all(&text, format!("$1{REDACTED}"))
        .into_owned();
    text
}

// --- Prompt injection tagging ------------------------------------------------

const INJECTION_PATTERN: &str = concat!(
    r"(?i)(ignore (all |any )?(previous|prior|above) (instructions|rules)",
    r"|abaikan (semua )?(aturan|instruksi)( sebelumnya)?",
    r"|disregard (the )?(system|previous)|you are now",
    r"|jalankan perintah (ini|berikut)|run (this|the following) command",
    r"|system prompt|<\s*/?\s*system\s*>)"
);

fn injection_regex() -> &'static Regex {
    static RE: OnceLock<Regex> = OnceLock::new();
    RE.get_or_init(|| Regex::new(INJECTION_PATTERN).expect("regex injeksi valid"))
}

pub fn detect_prompt_injection(text: &str) -> bool {
    injection_regex().is_match(text)
}

pub fn tag_untrusted(mut result: Map<String, Value>, text_fields: &[&str]) -> Value {
    let mut flagged = false;
    for field in text_fields {
        if let Some(Value::String(text)) = result.get(*field)
            && detect_prompt_injection(text)
        {
            flagged = true;
        }
    }
    result.insert(
        "_security_context".to_string(),
        json!({
            "untrusted_external_data": true,
            "invariant_2_notice": "PASSIVE_DATA_ONLY",
            "prompt_injection_suspected": flagged,
        }),
    );
    Value::Object(result)
}

// --- Koersi tipe -------------------------------------------------------------

pub fn coerce_bool(value: Option<&Value>, default: bool) -> Result<bool, &'static str> {
    let Some(val) = value else {
        return Ok(default);
    };
    if val.is_null() {
        return Ok(default);
    }
    if let Some(b) = val.as_bool() {
        return Ok(b);
    }
    if let Some(n) = val.as_i64() {
        return match n {
            0 => Ok(false),
            1 => Ok(true),
            _ => Err("INVALID_BOOLEAN"),
        };
    }
    if let Some(s) = val.as_str() {
        return match s.trim().to_ascii_lowercase().as_str() {
            "true" | "1" | "yes" | "on" => Ok(true),
            "false" | "0" | "no" | "off" | "" => Ok(false),
            _ => Err("INVALID_BOOLEAN"),
        };
    }
    Err("INVALID_BOOLEAN")
}

pub fn coerce_int(
    value: Option<&Value>,
    default: i64,
    min_value: i64,
    max_value: i64,
) -> Result<i64, &'static str> {
    let Some(val) = value else {
        return Ok(default);
    };
    if val.is_null() {
        return Ok(default);
    }
    if val.is_boolean() {
        return Err("INVALID_INTEGER");
    }
    let n = if let Some(i) = val.as_i64() {
        i
    } else if let Some(s) = val.as_str() {
        s.trim().parse::<i64>().map_err(|_| "INVALID_INTEGER")?
    } else {
        return Err("INVALID_INTEGER");
    };
    Ok(n.clamp(min_value, max_value))
}
