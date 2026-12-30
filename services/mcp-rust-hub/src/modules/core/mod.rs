//! Modul `core` — Gelombang 2 PRD 41 (TASK-371).
//!
//! Kontrak tool dibaca dari baseline beku `servers/tests/baselines/core.json` (22 tool).
//! Toolset `fs` tetap modul terpisah sesuai keputusan Gate 0 D4.

pub mod dev_tasks;
pub mod exec;
pub mod file_tools;
pub mod gdrive_tools;
pub mod pathguard;
pub mod security_tools;
pub mod shell_tools;
pub mod tools;
pub mod web_tools;

pub fn init() -> Result<(), String> {
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::pathguard::{AccessMode, resolve_safe_path, scrub_sensitive_data};
    use super::shell_tools::validate_command_str;
    use super::tools;
    use super::web_tools::ip_is_forbidden;
    use crate::modules::Module;
    use serde_json::json;
    use std::net::{IpAddr, Ipv4Addr, Ipv6Addr};

    #[test]
    fn module_identity_matches_manifest() {
        let module = Module::parse("core").expect("core harus terdaftar");
        assert_eq!(module, Module::Core);
        assert_eq!(module.id(), "core");
        assert_eq!(module.server_info_name(), "mcp-core-server");
        let list = module.list_tools().expect("list_tools core");
        assert_eq!(list.len(), 22);
    }

    #[test]
    fn pathguard_blocks_secrets_and_system_paths() {
        assert!(resolve_safe_path("/etc/passwd", AccessMode::Read).is_err());
        assert!(resolve_safe_path("relative/path", AccessMode::Read).is_err());
        assert!(resolve_safe_path("/tmp/ok_test_core.txt", AccessMode::Read).is_ok());
    }

    #[test]
    fn shell_policy_blocks_metacharacters_and_allows_safe_git() {
        assert!(!validate_command_str("ls; rm -rf /").0);
        assert!(!validate_command_str("rm -rf /tmp/x").0);
        assert!(validate_command_str("git status").0);
        assert!(validate_command_str("pwd").0);
    }

    #[test]
    fn ssrf_blocks_private_and_loopback_ips() {
        assert!(ip_is_forbidden(IpAddr::V4(Ipv4Addr::new(127, 0, 0, 1))));
        assert!(ip_is_forbidden(IpAddr::V4(Ipv4Addr::new(
            169, 254, 169, 254
        ))));
        assert!(ip_is_forbidden(IpAddr::V4(Ipv4Addr::new(10, 0, 0, 1))));
        assert!(ip_is_forbidden(IpAddr::V6(Ipv6Addr::LOCALHOST)));
        assert!(!ip_is_forbidden(IpAddr::V4(Ipv4Addr::new(
            93, 184, 216, 34
        ))));
    }

    #[test]
    fn scrub_redacts_tokens() {
        let s = scrub_sensitive_data("token=supersecretvalue123 ghp_abcdefghijklmnopqrstuvwxyz");
        assert!(!s.contains("supersecretvalue123"));
        assert!(!s.contains("ghp_abcdefghijklmnopqrstuvwxyz"));
    }

    #[test]
    fn file_tools_roundtrip_in_tmp() {
        let tmp = format!("/tmp/mcp_core_unit_{}.txt", std::process::id());
        let w = tools::dispatch("write_file", &json!({"path": tmp, "content": "hello rust"}));
        assert!(w.success);
        let r = tools::dispatch("read_file", &json!({"path": tmp}));
        assert!(r.success);
        assert_eq!(r.data.unwrap()["content"], "hello rust");
        let d = tools::dispatch("delete_file", &json!({"path": tmp}));
        assert!(d.success);
    }
}
