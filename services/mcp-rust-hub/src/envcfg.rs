//! Fallback loader `config/env/.env.*` ala `scripts/load_env.py` (override=False).
//! Variabel proses (`std::env`) selalu menang; file hanya mengisi yang belum ada.

use std::collections::HashMap;
use std::env;
use std::fs;
use std::sync::OnceLock;

use crate::paths::repo_root;

const ENV_FILES: [&str; 7] = [
    ".env.core",
    ".env.ai",
    ".env.workspace",
    ".env.cloud",
    ".env.messaging",
    ".env.integrations",
    ".env.openhands",
];

static FILE_ENV: OnceLock<HashMap<String, String>> = OnceLock::new();

fn parse_into(path: &std::path::Path, map: &mut HashMap<String, String>) {
    let Ok(raw) = fs::read_to_string(path) else {
        return;
    };
    for line in raw.lines() {
        let trimmed = line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            continue;
        }
        let trimmed = trimmed.strip_prefix("export ").unwrap_or(trimmed).trim();
        let Some((key, value)) = trimmed.split_once('=') else {
            continue;
        };
        let key = key.trim();
        if key.is_empty() || map.contains_key(key) {
            continue;
        }
        let mut value = value.trim().to_string();
        if value.len() >= 2 {
            let bytes = value.as_bytes();
            let first = bytes[0] as char;
            if (first == '"' || first == '\'') && bytes[bytes.len() - 1] as char == first {
                value = value[1..value.len() - 1].to_string();
            }
        }
        map.insert(key.to_string(), value);
    }
}

fn file_env() -> &'static HashMap<String, String> {
    FILE_ENV.get_or_init(|| {
        let mut map = HashMap::new();
        let env_dir = repo_root().join("config").join("env");
        for name in ENV_FILES {
            parse_into(&env_dir.join(name), &mut map);
        }
        parse_into(&repo_root().join(".env"), &mut map);
        map
    })
}

pub fn get(key: &str) -> Option<String> {
    if let Ok(value) = env::var(key) {
        return Some(value);
    }
    file_env().get(key).cloned()
}

pub fn truthy(key: &str, accepted: &[&str]) -> bool {
    get(key)
        .map(|value| accepted.contains(&value.trim().to_lowercase().as_str()))
        .unwrap_or(false)
}
