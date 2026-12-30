//! Port `servers/bridge/tools/credentials.py`: layered, redaction-first credential
//! loading (`BRIDGE_LEGACY_ENV` → `config/env/.env.*` → process env dengan
//! `BRIDGE_ENV_OVERRIDE=1`), masking, dan `scrub()`.

use std::collections::HashMap;
use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::{LazyLock, OnceLock};

use regex::Regex;
use serde_json::{Map, Value, json};

use crate::modules::bridge::pyutil;
use crate::paths::repo_root;

const PROVIDER_KEYS: [(&str, &[&str]); 5] = [
    (
        "gemini",
        &["GEMINI_API_KEY", "GEMINI_MODEL", "GOOGLE_API_KEY"],
    ),
    ("telegram", &["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"]),
    (
        "gmail",
        &[
            "GMAIL_CREDENTIALS_PATH",
            "GMAIL_TOKEN_PATH",
            "GOOGLE_WORKSPACE_CREDENTIALS_PATH",
            "GOOGLE_WORKSPACE_TOKEN_FILE",
            "GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE",
            "GOOGLE_WORKSPACE_OAUTH_CLIENT_FILE",
        ],
    ),
    (
        "vision",
        &[
            "GOOGLE_VISION_API_KEY",
            "GOOGLE_VISION_CREDENTIALS_PATH",
            "GOOGLE_WORKSPACE_CREDENTIALS_PATH",
            "GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE",
        ],
    ),
    (
        "mikrotik",
        &[
            "MIKROTIK_HOST",
            "MIKROTIK_PORT",
            "MIKROTIK_USER",
            "MIKROTIK_PASSWORD",
            "MIKROTIK_SCHEME",
            "MIKROTIK_TLS_VERIFY",
            "MIKROTIK_SSH_PORT",
            "MIKROTIK2_HOST",
            "MIKROTIK2_PORT",
            "MIKROTIK2_USER",
            "MIKROTIK2_PASSWORD",
            "MIKROTIK2_SCHEME",
            "MIKROTIK2_TLS_VERIFY",
            "MIKROTIK2_SSH_PORT",
        ],
    ),
];

/// `ALL_BRIDGE_KEYS` Python: irisan unik dari semua grup, terurut leksikografis.
static ALL_BRIDGE_KEYS: LazyLock<Vec<&'static str>> = LazyLock::new(|| {
    let mut keys: Vec<&'static str> = PROVIDER_KEYS
        .iter()
        .flat_map(|(_, keys)| keys.iter().copied())
        .collect();
    keys.sort_unstable();
    keys.dedup();
    keys
});

const SECRET_KEY_MARKERS: [&str; 6] = ["TOKEN", "PASSWORD", "SECRET", "API_KEY", "PAT", "_KEY"];
const MASK_PLACEHOLDERS: [&str; 6] = ["changeme", "your_", "<empty>", "xxx", "placeholder", "todo"];

const PROVIDER_REQUIREMENTS: [(&str, &[&str], &[&str]); 6] = [
    (
        "gemini",
        &[],
        &["GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_VISION_API_KEY"],
    ),
    ("telegram", &["TELEGRAM_BOT_TOKEN"], &[]),
    ("gmail", &["GMAIL_TOKEN_PATH"], &[]),
    (
        "vision",
        &[],
        &["GOOGLE_WORKSPACE_CREDENTIALS_PATH", "GOOGLE_VISION_API_KEY"],
    ),
    (
        "mikrotik",
        &["MIKROTIK_HOST", "MIKROTIK_USER", "MIKROTIK_PASSWORD"],
        &[],
    ),
    (
        "mikrotik2",
        &["MIKROTIK2_HOST", "MIKROTIK2_USER", "MIKROTIK2_PASSWORD"],
        &[],
    ),
];

struct Resolution {
    /// Urutan sisip dict Python `store.items()` (dipertahankan saat update).
    entries: Vec<(String, (String, String))>,
    conflicts: Vec<String>,
    shadowed: Vec<(String, String)>,
    env_override_enabled: bool,
    legacy_path: PathBuf,
    legacy_exists: bool,
    config_dir: PathBuf,
    config_dir_exists: bool,
    config_files: Vec<PathBuf>,
}

static RESOLUTION: OnceLock<Resolution> = OnceLock::new();

fn live_env_name_re() -> &'static Regex {
    static RE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^\.env\.[a-z0-9_-]+$").unwrap());
    &RE
}

fn token_patterns() -> &'static Vec<Regex> {
    static PATTERNS: LazyLock<Vec<Regex>> = LazyLock::new(|| {
        [
            r"AIza[0-9A-Za-z_\-]{30,}",
            r"AQ\.[0-9A-Za-z_\-]{10,}",
            r"ghp_[0-9A-Za-z]{30,}",
            r"github_pat_[0-9A-Za-z_]{20,}",
            r"sk-[0-9A-Za-z]{20,}",
            r"\d{6,12}:[A-Za-z0-9_\-]{30,}",
        ]
        .iter()
        .map(|pattern| Regex::new(pattern).unwrap())
        .collect()
    });
    &PATTERNS
}

fn query_token_re() -> &'static Regex {
    static RE: LazyLock<Regex> =
        LazyLock::new(|| Regex::new(r#"(?i)(key|token|password|secret)=([^&\s"']+)"#).unwrap());
    &RE
}

fn parse_env_file(path: &Path) -> Vec<(String, String)> {
    let Ok(raw) = fs::read_to_string(path) else {
        return Vec::new();
    };
    let mut result: Vec<(String, String)> = Vec::new();
    for line in raw.lines() {
        let line = line.trim();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        let Some((key, value)) = line.split_once('=') else {
            continue;
        };
        let key = key.trim();
        let value = value.trim().trim_matches('"').trim_matches('\'');
        if key.is_empty() {
            continue;
        }
        if let Some(entry) = result.iter_mut().find(|(existing, _)| existing == key) {
            entry.1 = value.to_string();
        } else {
            result.push((key.to_string(), value.to_string()));
        }
    }
    result
}

fn config_env_files(dir: &Path) -> Vec<PathBuf> {
    if !dir.exists() {
        return Vec::new();
    }
    let Ok(read_dir) = fs::read_dir(dir) else {
        return Vec::new();
    };
    let mut files: Vec<PathBuf> = Vec::new();
    for entry in read_dir.flatten() {
        let path = entry.path();
        if !path.is_file() {
            continue;
        }
        let Some(name) = path.file_name().and_then(|name| name.to_str()) else {
            continue;
        };
        if live_env_name_re().is_match(name) {
            files.push(path);
        }
    }
    files.sort_by(|left, right| left.file_name().cmp(&right.file_name()));
    files
}

fn allow_env_override() -> bool {
    env::var("BRIDGE_ENV_OVERRIDE")
        .map(|value| {
            matches!(
                value.trim().to_lowercase().as_str(),
                "1" | "true" | "yes" | "on"
            )
        })
        .unwrap_or(false)
}

fn env_path(var: &str, fallback: PathBuf) -> PathBuf {
    match env::var(var) {
        Ok(value) => PathBuf::from(value),
        Err(_) => fallback,
    }
}

fn load_layer(
    layer: Vec<(String, String)>,
    source: &str,
    store: &mut Vec<(String, (String, String))>,
    conflicts: &mut Vec<String>,
) {
    let known: HashMap<&'static str, ()> = ALL_BRIDGE_KEYS.iter().map(|key| (*key, ())).collect();
    for (key, value) in layer {
        if !known.contains_key(key.as_str()) {
            continue;
        }
        if let Some((_, (existing_value, _))) = store.iter().find(|(existing, _)| existing == &key)
            && existing_value != &value
            && !conflicts.contains(&key)
        {
            conflicts.push(key.clone());
        }
        if let Some(entry) = store.iter_mut().find(|(existing, _)| existing == &key) {
            entry.1 = (value, source.to_string());
        } else {
            store.push((key, (value, source.to_string())));
        }
    }
}

fn build_resolution() -> Resolution {
    let root = repo_root();
    let config_dir = env_path("BRIDGE_ENV_DIR", root.join("config").join("env"));
    let legacy_path = env_path(
        "BRIDGE_LEGACY_ENV",
        root.join("services").join("modular-mcp").join(".env"),
    );
    let config_dir_exists = config_dir.exists();
    let legacy_exists = legacy_path.exists();
    let config_files = config_env_files(&config_dir);
    let env_override_enabled = allow_env_override();

    let mut store: Vec<(String, (String, String))> = Vec::new();
    let mut conflicts: Vec<String> = Vec::new();

    if legacy_exists {
        load_layer(
            parse_env_file(&legacy_path),
            &legacy_path.to_string_lossy(),
            &mut store,
            &mut conflicts,
        );
    }
    for path in &config_files {
        load_layer(
            parse_env_file(path),
            &path.to_string_lossy(),
            &mut store,
            &mut conflicts,
        );
    }

    let mut shadowed: Vec<(String, String)> = Vec::new();
    for key in ALL_BRIDGE_KEYS.iter() {
        let Ok(env_val) = env::var(key) else {
            continue;
        };
        if let Some((_, (file_value, file_source))) =
            store.iter().find(|(existing, _)| existing == key)
            && !file_value.is_empty()
            && file_value != &env_val
        {
            shadowed.push(((*key).to_string(), file_source.clone()));
        }
        if env_override_enabled {
            load_layer(
                vec![((*key).to_string(), env_val)],
                "process-env",
                &mut store,
                &mut conflicts,
            );
        }
    }

    Resolution {
        entries: store,
        conflicts,
        shadowed,
        env_override_enabled,
        legacy_path,
        legacy_exists,
        config_dir,
        config_dir_exists,
        config_files,
    }
}

fn resolution() -> &'static Resolution {
    RESOLUTION.get_or_init(build_resolution)
}

fn lookup<'a>(res: &'a Resolution, key: &'a str) -> Option<&'a (String, String)> {
    res.entries
        .iter()
        .find(|(existing, _)| existing == key)
        .map(|(_, entry)| entry)
}

/// `resolve(key)` — `Some((value, source))` hanya bila nilai non-kosong.
pub fn resolve(key: &str) -> Option<(String, String)> {
    let entry = lookup(resolution(), key)?;
    if entry.0.is_empty() {
        None
    } else {
        Some(entry.clone())
    }
}

pub fn get(key: &str) -> String {
    resolve(key).map(|entry| entry.0).unwrap_or_default()
}

pub fn require(key: &str) -> Result<String, String> {
    resolve(key).map(|entry| entry.0).ok_or_else(|| {
        format!(
            "Credential '{key}' is not configured. Add it to services/modular-mcp/.env or config/env/.env.<domain>."
        )
    })
}

pub fn is_configured(keys: &[&str]) -> bool {
    keys.iter().all(|key| resolve(key).is_some())
}

pub fn source_of(key: &str) -> String {
    resolve(key).map(|entry| entry.1).unwrap_or_default()
}

pub fn mask(value: &str) -> String {
    if value.is_empty() {
        return "<EMPTY>".to_string();
    }
    let chars: Vec<char> = value.chars().collect();
    if chars.len() <= 6 {
        return "*".repeat(chars.len());
    }
    let first: String = chars[..3].iter().collect();
    let last: String = chars[chars.len() - 2..].iter().collect();
    format!("{first}...{last} (len={})", chars.len())
}

fn is_secret_key(key: &str) -> bool {
    let upper = key.to_uppercase();
    SECRET_KEY_MARKERS
        .iter()
        .any(|marker| upper.contains(marker))
}

fn known_secret_values(res: &Resolution) -> Vec<String> {
    let mut values = Vec::new();
    for (key, (value, _)) in res.entries.iter() {
        if is_secret_key(key) && pyutil::chars_len(value) >= 6 {
            values.push(value.clone());
        }
    }
    values
}

pub fn scrub(text: &str) -> String {
    let res = resolution();
    let mut out = text.to_string();
    for value in known_secret_values(res) {
        if !value.is_empty() && out.contains(&value) {
            out = out.replace(&value, "<REDACTED>");
        }
    }
    for pattern in token_patterns() {
        out = pattern.replace_all(&out, "<REDACTED>").into_owned();
    }
    query_token_re()
        .replace_all(&out, "${1}=<REDACTED>")
        .into_owned()
}

fn looks_placeholder(value: &str) -> bool {
    let lowered = value.to_lowercase();
    MASK_PLACEHOLDERS
        .iter()
        .any(|marker| !marker.is_empty() && lowered.contains(marker))
}

/// Port `inventory()` — hanya nama key, status, sumber, dan bentuk mask; tanpa nilai.
pub fn inventory() -> Value {
    let res = resolution();
    let mut providers = Map::new();
    for (provider, required, any_of) in PROVIDER_REQUIREMENTS {
        let mut missing: Vec<String> = Vec::new();
        let mut satisfied_by: Option<String> = None;
        if !any_of.is_empty() {
            satisfied_by = any_of
                .iter()
                .find(|key| resolve(key).is_some())
                .map(|key| (*key).to_string());
            if satisfied_by.is_none() {
                missing = any_of.iter().map(|key| (*key).to_string()).collect();
            }
        } else {
            missing = required
                .iter()
                .filter(|key| resolve(key).is_none())
                .map(|key| (*key).to_string())
                .collect();
        }
        let checked: Vec<&str> = if !required.is_empty() {
            required.to_vec()
        } else {
            any_of.to_vec()
        };
        let placeholder: Vec<String> = checked
            .iter()
            .filter(|key| resolve(key).is_some())
            .filter(|key| looks_placeholder(&resolve(key).unwrap().0))
            .map(|key| (*key).to_string())
            .collect();
        providers.insert(
            provider.to_string(),
            json!({
                "configured": missing.is_empty(),
                "required_keys": checked,
                "any_of": if any_of.is_empty() { Value::Null } else { json!(any_of) },
                "satisfied_by": satisfied_by,
                "missing_keys": missing,
                "placeholder_keys": placeholder,
            }),
        );
    }

    let mut keys = Map::new();
    for key in ALL_BRIDGE_KEYS.iter() {
        match resolve(key) {
            None => {
                keys.insert(
                    (*key).to_string(),
                    json!({"configured": false, "source": "", "preview": "<EMPTY>"}),
                );
            }
            Some((value, source)) => {
                let preview = if is_secret_key(key) {
                    mask(&value)
                } else {
                    value
                };
                keys.insert(
                    (*key).to_string(),
                    json!({"configured": true, "source": source, "preview": preview}),
                );
            }
        }
    }

    let config_files: Vec<String> = res
        .config_files
        .iter()
        .map(|path| path.to_string_lossy().into_owned())
        .collect();
    let shadowed: Map<String, Value> = res
        .shadowed
        .iter()
        .map(|(key, source)| (key.clone(), json!(source)))
        .collect();

    json!({
        "providers": providers,
        "keys": keys,
        "conflicts": res.conflicts,
        "process_env_shadowed": shadowed,
        "env_override_enabled": res.env_override_enabled,
        "env_sources": {
            "legacy": if res.legacy_exists { Some(res.legacy_path.to_string_lossy().into_owned()) } else { None },
            "config_dir": if res.config_dir_exists { Some(res.config_dir.to_string_lossy().into_owned()) } else { None },
            "config_files": config_files,
        },
    })
}
