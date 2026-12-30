//! Port `servers/memory/namespace.py` — namespace kanonik MemForge + principal.

use std::env;
use std::sync::LazyLock;

use regex::Regex;

pub const BOT_SATRIA: &str = "puu:satria:memory";
pub const QUARANTINE: &str = "puu:arsip:uncategorized";

const FORBIDDEN_NAMESPACES: [&str; 4] = ["", "default", "bot:satria:memory", "antigravity"];
const TRUTHY: [&str; 4] = ["1", "true", "yes", "on"];

static CANONICAL_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(
        r"^(?:puu|ghs):[a-z0-9][a-z0-9_\-]{0,38}:[a-z0-9][a-z0-9_\-]{0,38}$|^shared_[a-z0-9][a-z0-9_\-]{0,38}$",
    )
    .expect("regex valid")
});

fn display_opt(namespace: Option<&str>) -> String {
    namespace
        .map(str::to_string)
        .unwrap_or_else(|| "None".to_string())
}

pub fn normalize(namespace: Option<&str>) -> String {
    let clean = namespace.unwrap_or("").trim();
    if clean == "bot:satria:memory" {
        BOT_SATRIA.to_string()
    } else {
        clean.to_string()
    }
}

pub fn is_shared(namespace: Option<&str>) -> bool {
    normalize(namespace).starts_with("shared_")
}

pub fn is_canonical(namespace: Option<&str>) -> bool {
    CANONICAL_RE.is_match(&normalize(namespace))
}

fn env_truthy(key: &str) -> bool {
    env::var(key)
        .map(|value| TRUTHY.contains(&value.trim().to_lowercase().as_str()))
        .unwrap_or(false)
}

fn legacy_allowed() -> bool {
    env_truthy("MEMORY_ALLOW_LEGACY_NAMESPACE")
}

fn require_principal() -> bool {
    env_truthy("MEMORY_REQUIRE_PRINCIPAL")
}

pub fn validate_read(namespace: Option<&str>) -> Result<String, String> {
    let clean = normalize(namespace);
    if FORBIDDEN_NAMESPACES.contains(&clean.to_lowercase().as_str()) || clean.is_empty() {
        return Err(format!(
            "namespace '{}' dilarang; gunakan namespace resmi (mis. '{}' atau 'shared_tech')",
            display_opt(namespace),
            BOT_SATRIA
        ));
    }
    if !is_canonical(Some(&clean)) && !legacy_allowed() {
        // Legacy non-terlarang tetap boleh dibaca demi histori.
        return Ok(clean);
    }
    Ok(clean)
}

pub fn validate_write(namespace: Option<&str>) -> Result<String, String> {
    let clean = normalize(namespace);
    if FORBIDDEN_NAMESPACES.contains(&clean.to_lowercase().as_str()) || clean.is_empty() {
        return Err(format!(
            "namespace '{}' dilarang; gunakan '{}' atau 'shared_*'",
            display_opt(namespace),
            BOT_SATRIA
        ));
    }
    if !is_canonical(Some(&clean)) && !legacy_allowed() {
        return Err(format!(
            "namespace '{}' bukan konvensi resmi (puu:*, ghs:*, shared_*); set MEMORY_ALLOW_LEGACY_NAMESPACE=1 bila darurat",
            display_opt(namespace)
        ));
    }
    Ok(clean)
}

pub fn allows(principal: Option<&str>, target: Option<&str>, write: bool) -> bool {
    let target_ns = normalize(target);
    let principal_ns = normalize(principal);
    if target_ns.is_empty() {
        return false;
    }
    if !principal_ns.is_empty() && principal_ns == target_ns {
        return true;
    }
    if is_shared(Some(&target_ns)) {
        if !write {
            return true;
        }
        if !principal_ns.is_empty() {
            return principal_ns == "puu:orchestrator:main"
                || principal_ns == "shared_orchestrator";
        }
        return !require_principal();
    }
    if principal_ns.is_empty() {
        if write && require_principal() {
            return false;
        }
        return true;
    }
    false
}
