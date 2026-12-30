//! Penegakan cakupan path Office per-unit/peran (`config/office-path-scope.json`, TASK-336).
//!
//! Mendukung:
//! - `MANDATORY_DENIED` yang selalu ditolak (`config/env`, `storage/backups`, `.git`, `/root`, `/etc`).
//! - Mode `enforce: false` (log-only `office_path_scope_would_deny`) atau `enforce: true` (403/`path_scope_denied`).
//! - Override darurat `OFFICE_PATH_SCOPE_ENFORCE=0` untuk rollback instan.

use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};

use serde::Deserialize;
use tracing::warn;

const MANDATORY_DENIED: &[&str] = &["config/env", "storage/backups", ".git", "/root", "/etc"];

#[derive(Debug, Clone, Deserialize, Default)]
pub struct OfficePathScopeConfig {
    #[serde(default)]
    pub enforce: bool,
    #[serde(default)]
    pub shared_prefixes: Vec<String>,
    #[serde(default)]
    pub always_denied: Vec<String>,
    #[serde(default)]
    pub roles: HashMap<String, String>,
    #[serde(default)]
    pub units: HashMap<String, Vec<String>>,
}

#[derive(Debug, Clone, Default)]
pub struct CallerContext {
    pub role: String,
    pub unit_code: String,
}

impl CallerContext {
    #[must_use]
    pub fn from_env() -> Self {
        Self {
            role: std::env::var("MCP_CALLER_ROLE")
                .ok()
                .map(|s| s.trim().to_ascii_uppercase())
                .filter(|s| !s.is_empty())
                .unwrap_or_else(|| "STAF_UNIT".to_string()),
            unit_code: std::env::var("MCP_CALLER_UNIT")
                .ok()
                .map(|s| s.trim().to_ascii_uppercase())
                .filter(|s| !s.is_empty())
                .unwrap_or_default(),
        }
    }
}

fn repo_root() -> PathBuf {
    if let Ok(root) = std::env::var("MCP_ROOT")
        && !root.trim().is_empty()
    {
        return PathBuf::from(root);
    }
    std::env::current_dir().unwrap_or_else(|_| PathBuf::from("/home/aseps/MCP"))
}

pub fn load_config() -> OfficePathScopeConfig {
    let path = repo_root().join("config").join("office-path-scope.json");
    let Ok(raw) = fs::read_to_string(path) else {
        return OfficePathScopeConfig::default();
    };
    serde_json::from_str(&raw).unwrap_or_default()
}

fn is_mandatory_denied(resolved: &Path, cfg: &OfficePathScopeConfig) -> bool {
    let norm = resolved.to_string_lossy().replace('\\', "/");
    for pat in MANDATORY_DENIED
        .iter()
        .copied()
        .chain(cfg.always_denied.iter().map(String::as_str))
    {
        let p = pat.trim().trim_end_matches('/');
        if p.is_empty() {
            continue;
        }
        if p.starts_with('/') {
            if norm == p || norm.starts_with(&format!("{p}/")) {
                return true;
            }
        } else if norm.contains(&format!("/{p}/")) || norm.ends_with(&format!("/{p}")) {
            return true;
        }
    }
    false
}

fn matches_any_prefix(resolved: &Path, prefixes: &[String]) -> bool {
    let norm = resolved.to_string_lossy().replace('\\', "/");
    let root = repo_root();
    prefixes.iter().any(|raw| {
        let trimmed = raw.trim().trim_end_matches('/');
        if trimmed.is_empty() {
            return false;
        }
        let abs = if trimmed.starts_with('/') {
            trimmed.to_string()
        } else {
            root.join(trimmed).to_string_lossy().replace('\\', "/")
        };
        let p = abs.trim_end_matches('/');
        norm == p || norm.starts_with(&format!("{p}/"))
    })
}

fn should_enforce(cfg: &OfficePathScopeConfig) -> bool {
    if let Ok(val) = std::env::var("OFFICE_PATH_SCOPE_ENFORCE") {
        let trimmed = val.trim();
        if trimmed == "0" || trimmed.eq_ignore_ascii_case("false") {
            return false;
        }
        if (trimmed == "1" || trimmed.eq_ignore_ascii_case("true")) && !cfg.units.is_empty() {
            return true;
        }
    }
    cfg.enforce && !cfg.units.is_empty()
}

/// Evaluasi cakupan path dengan konfigurasi & konteks pemanggil.
pub fn check_with(
    resolved: &Path,
    cfg: &OfficePathScopeConfig,
    ctx: &CallerContext,
) -> Result<(), String> {
    if is_mandatory_denied(resolved, cfg) {
        return Err("path_mandatory_denied".to_string());
    }

    let role_rule = cfg
        .roles
        .get(&ctx.role)
        .map(String::as_str)
        .unwrap_or("unit:{unit_code}");

    if role_rule == "*" || role_rule == "unit:*" {
        return Ok(());
    }

    if matches_any_prefix(resolved, &cfg.shared_prefixes) {
        return Ok(());
    }

    let unit_allowed = if !ctx.unit_code.is_empty() {
        cfg.units
            .get(&ctx.unit_code)
            .is_some_and(|prefixes| matches_any_prefix(resolved, prefixes))
    } else {
        // Tanpa konteks unit eksplisit, cocokkan bila termasuk salah satu unit terdaftar.
        cfg.units
            .values()
            .any(|prefixes| matches_any_prefix(resolved, prefixes))
    };

    if unit_allowed {
        return Ok(());
    }

    if should_enforce(cfg) {
        return Err("path_scope_denied".to_string());
    }

    warn!(
        target: "office_path_scope_would_deny",
        role = %ctx.role,
        unit = %ctx.unit_code,
        path = %resolved.display(),
        "Path di luar cakupan unit (mode log-only)"
    );
    Ok(())
}

/// Evaluasi path menggunakan konfigurasi disk & env pemanggil aktif.
pub fn check_scope(resolved: &Path) -> Result<(), String> {
    let cfg = load_config();
    let ctx = CallerContext::from_env();
    check_with(resolved, &cfg, &ctx)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample_cfg(enforce: bool) -> OfficePathScopeConfig {
        let mut roles = HashMap::new();
        roles.insert("STAF_UNIT".into(), "unit:{unit_code}".into());
        roles.insert("PIMPINAN_UNIT".into(), "unit:*".into());
        roles.insert("SUPERADMIN".into(), "*".into());

        let mut units = HashMap::new();
        units.insert("SETDITJEN".into(), vec!["/home/aseps/MCP/workspace/setditjen".into()]);
        units.insert("SUPD_II".into(), vec!["/mnt/c/Users/aseps/OneDrive/PUU BANGDA".into()]);

        OfficePathScopeConfig {
            enforce,
            shared_prefixes: vec!["/home/aseps/MCP/docs".into()],
            always_denied: vec!["config/env".into(), "storage/backups".into()],
            roles,
            units,
        }
    }

    #[test]
    fn mandatory_denied_always_blocks_secrets_and_git() {
        let cfg = sample_cfg(false);
        let ctx = CallerContext {
            role: "SUPERADMIN".into(),
            unit_code: "SETDITJEN".into(),
        };
        assert!(check_with(Path::new("/home/aseps/MCP/config/env/.env.core"), &cfg, &ctx).is_err());
        assert!(check_with(Path::new("/home/aseps/MCP/storage/backups/db.sql"), &cfg, &ctx).is_err());
        assert!(check_with(Path::new("/home/aseps/MCP/.git/config"), &cfg, &ctx).is_err());
    }

    #[test]
    fn cross_unit_and_downloads_blocked_when_enforced_but_allowed_in_log_only() {
        let staf_setditjen = CallerContext {
            role: "STAF_UNIT".into(),
            unit_code: "SETDITJEN".into(),
        };
        let other_unit = Path::new("/mnt/c/Users/aseps/OneDrive/PUU BANGDA/surat.docx");
        let downloads = Path::new("/mnt/c/Users/aseps/Downloads/file.docx");

        assert!(check_with(other_unit, &sample_cfg(false), &staf_setditjen).is_ok());
        assert_eq!(
            check_with(other_unit, &sample_cfg(true), &staf_setditjen).unwrap_err(),
            "path_scope_denied"
        );
        assert_eq!(
            check_with(downloads, &sample_cfg(true), &staf_setditjen).unwrap_err(),
            "path_scope_denied"
        );
        assert!(check_with(
            Path::new("/home/aseps/MCP/workspace/setditjen/nd.docx"),
            &sample_cfg(true),
            &staf_setditjen
        )
        .is_ok());
    }

    #[test]
    fn shared_prefixes_and_pimpinan_allowed_when_enforced() {
        let staf = CallerContext {
            role: "STAF_UNIT".into(),
            unit_code: "SETDITJEN".into(),
        };
        let pimpinan = CallerContext {
            role: "PIMPINAN_UNIT".into(),
            unit_code: "SETDITJEN".into(),
        };
        let cfg = sample_cfg(true);
        assert!(check_with(Path::new("/home/aseps/MCP/docs/README.md"), &cfg, &staf).is_ok());
        assert!(check_with(Path::new("/mnt/c/Users/aseps/Downloads/a.pdf"), &cfg, &pimpinan).is_ok());
    }
}
