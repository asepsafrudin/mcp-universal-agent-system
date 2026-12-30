//! Port `servers/knowledge/namespace.py` — validasi namespace kanonik korpus.

use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

use regex::Regex;
use serde_json::Value;

use crate::paths::repo_root;

#[derive(Debug, Clone)]
pub struct NamespaceError {
    pub code: String,
    pub message: String,
}

impl NamespaceError {
    pub fn new(code: impl Into<String>, message: impl Into<String>) -> Self {
        Self {
            code: code.into(),
            message: message.into(),
        }
    }
}

static CANONICAL_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(
        r"^(?:puu|ghs):[a-z0-9][a-z0-9_\-]{0,38}:[a-z0-9][a-z0-9_\-]{0,38}$|^shared_[a-z0-9][a-z0-9_\-]{0,38}$",
    )
    .expect("regex valid")
});
static TEST_RE: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^test_[a-z0-9][a-z0-9_\-]{0,38}$").expect("regex valid"));
static CHARSET_RE: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^[A-Za-z0-9][A-Za-z0-9._:\-]{0,63}$").expect("regex valid"));

pub const FORBIDDEN_NAMESPACES: [&str; 4] = ["", "default", "public", "knowledge"];
pub const TRUTHY: [&str; 4] = ["1", "true", "yes", "on"];

pub fn registry_path() -> PathBuf {
    repo_root().join("config").join("knowledge-namespaces.json")
}

pub fn normalize(project: Option<&str>) -> String {
    project.unwrap_or("").trim().to_string()
}

pub fn registry() -> Vec<(String, Value)> {
    let path = registry_path();
    let Ok(raw) = fs::read_to_string(path) else {
        return Vec::new();
    };
    let Ok(document) = serde_json::from_str::<Value>(&raw) else {
        return Vec::new();
    };
    let mut corpora = Vec::new();
    if let Some(items) = document.get("corpora").and_then(Value::as_array) {
        for item in items {
            if let Some(map) = item.as_object()
                && let Some(namespace) = map.get("namespace").and_then(Value::as_str)
                && !namespace.is_empty()
            {
                corpora.push((namespace.to_string(), item.clone()));
            }
        }
    }
    corpora
}

pub fn entry(project: Option<&str>) -> Option<Value> {
    let normalized = normalize(project);
    registry()
        .into_iter()
        .find(|(namespace, _)| namespace == &normalized)
        .map(|(_, entry)| entry)
}

pub fn is_test(project: Option<&str>) -> bool {
    TEST_RE.is_match(&normalize(project))
}

pub fn is_canonical(project: Option<&str>) -> bool {
    CANONICAL_RE.is_match(&normalize(project))
}

pub fn is_registered(project: Option<&str>) -> bool {
    entry(project).is_some()
}

fn allow_unregistered() -> bool {
    env::var("KNOWLEDGE_ALLOW_UNREGISTERED_PROJECT")
        .map(|value| TRUTHY.contains(&value.trim().to_lowercase().as_str()))
        .unwrap_or(false)
}

pub fn validate_project(project: Option<&str>) -> Result<String, NamespaceError> {
    let clean = normalize(project);
    if FORBIDDEN_NAMESPACES.contains(&clean.to_lowercase().as_str()) || !CHARSET_RE.is_match(&clean)
    {
        return Err(NamespaceError::new(
            "INVALID_PROJECT",
            "Nama project tidak valid (gunakan [A-Za-z0-9._:-], maks 64 karakter)",
        ));
    }
    if is_test(Some(&clean)) || is_registered(Some(&clean)) {
        return Ok(clean);
    }
    if !is_canonical(Some(&clean)) {
        return Err(NamespaceError::new(
            "INVALID_PROJECT",
            format!("Namespace '{clean}' bukan konvensi resmi (puu:*, ghs:*, shared_*, test_*)"),
        ));
    }
    if allow_unregistered() {
        return Ok(clean);
    }
    Err(NamespaceError::new(
        "UNREGISTERED_PROJECT",
        format!("Namespace '{clean}' belum terdaftar di config/knowledge-namespaces.json"),
    ))
}

fn resolve_manifest_path(path: &Path) -> PathBuf {
    if let Ok(canonical) = fs::canonicalize(path) {
        return canonical;
    }
    path.to_path_buf()
}

pub fn registered_root(project: Option<&str>) -> Option<PathBuf> {
    let item = entry(project)?;
    let root = item.get("root").and_then(Value::as_str)?;
    if root.is_empty() {
        return None;
    }
    Some(resolve_manifest_path(&repo_root().join(root)))
}

pub fn validate_root(project: Option<&str>, resolved: &Path) -> Option<&'static str> {
    let base = registered_root(project)?;
    let inside = resolved == base || resolved.starts_with(&base);
    if inside {
        None
    } else {
        Some("ROOT_OUTSIDE_NAMESPACE")
    }
}
