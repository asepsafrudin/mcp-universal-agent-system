//! Orchestrator configuration — downstream server registry & runtime limits.

use std::collections::HashMap;
use std::env;

/// Server ID for this orchestrator.
pub const SERVER_ID: &str = "orchestrator";

/// The orchestrator depends on the decision server for routing.
/// It is a hard dependency: without it, planning cannot be honest.
pub const PLANNING_DEPENDENCY: &str = "decision";

/// Default downstream server URLs.
fn defaults() -> HashMap<&'static str, String> {
    let mut map = HashMap::new();
    map.insert("core", "http://127.0.0.1:8002".to_string());
    map.insert("memory", "http://127.0.0.1:8004".to_string());
    map.insert("knowledge", "http://127.0.0.1:8005".to_string());
    map.insert("skills", "http://127.0.0.1:8006".to_string());
    map.insert("document", "http://127.0.0.1:8007".to_string());
    map.insert("bridge", "http://127.0.0.1:8008".to_string());
    map.insert("decision", "http://127.0.0.1:8009".to_string());
    map.insert("orchestrator", "http://127.0.0.1:8010".to_string());
    map.insert("office", "http://127.0.0.1:8017".to_string());
    map.insert("ula", "http://127.0.0.1:8018".to_string());
    map.insert("legal", "http://127.0.0.1:8019".to_string());
    map.insert("fs", "http://127.0.0.1:8020".to_string());
    map
}

/// Per-request timeouts (seconds).
pub fn probe_timeout() -> f64 {
    env::var("ORCH_PROBE_TIMEOUT")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(3.0)
}

pub fn call_timeout() -> f64 {
    env::var("ORCH_CALL_TIMEOUT")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(60.0)
}

pub fn max_retries() -> usize {
    env::var("ORCH_MAX_RETRIES")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(2)
}

/// Optional autonomous dispatch tick interval in seconds (`0` = disabled).
pub fn auto_dispatch_interval_secs() -> u64 {
    env::var("ORCH_AUTODISPATCH_INTERVAL_SECS")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(0)
}

/// Default isolated namespace for Task Manager goals (never `default`).
pub fn default_namespace() -> String {
    for key in ["ORCH_DEFAULT_NAMESPACE", "TASK_MANAGER_NAMESPACE"] {
        if let Ok(val) = env::var(key) {
            let trimmed = val.trim();
            if !trimmed.is_empty() && !trimmed.eq_ignore_ascii_case("default") {
                return trimmed.to_string();
            }
        }
    }
    "shared_tech".to_string()
}

/// Concurrency limits for Closed-Loop Controller (`goal_dispatch`).
pub fn max_concurrent_total() -> usize {
    env::var("TASK_MANAGER_MAX_CONCURRENT")
        .or_else(|_| env::var("ORCH_MAX_CONCURRENT"))
        .ok()
        .and_then(|v| v.parse::<usize>().ok())
        .filter(|&n| n > 0)
        .unwrap_or(4)
}

pub fn category_limit(category: &str) -> usize {
    let env_key = match category {
        "io" => Some("TASK_MANAGER_MAX_IO"),
        "llm" => Some("TASK_MANAGER_MAX_LLM"),
        "general" => Some("TASK_MANAGER_MAX_GENERAL"),
        "hitl" => return 1,
        _ => None,
    };
    if let Some(key) = env_key
        && let Ok(raw) = env::var(key)
        && let Ok(parsed) = raw.parse::<usize>()
        && parsed > 0
    {
        return parsed;
    }
    match category {
        "io" | "llm" | "general" => 2,
        _ => max_concurrent_total(),
    }
}

/// When set, the orchestrator refuses to start if a hard dependency is missing.
pub fn require_deps() -> bool {
    env::var("ORCH_REQUIRE_DEPS")
        .map(|v| {
            matches!(
                v.trim().to_lowercase().as_str(),
                "1" | "true" | "yes" | "on"
            )
        })
        .unwrap_or(false)
}

/// Base URL for a downstream server (env overridable).
pub fn server_url(name: &str) -> String {
    let env_key = format!("ORCH_{}_URL", name.to_uppercase());
    env::var(&env_key)
        .unwrap_or_else(|_| defaults().get(name).cloned().unwrap_or_default())
        .trim_end_matches('/')
        .to_string()
}

/// All downstream server URLs.
pub fn server_urls() -> HashMap<String, String> {
    defaults()
        .into_keys()
        .map(|k| (k.to_string(), server_url(k)))
        .collect()
}

/// Known server names (sorted).
pub fn known_servers() -> Vec<String> {
    let mut names: Vec<String> = defaults().keys().map(|k| k.to_string()).collect();
    names.sort();
    names
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn known_servers_includes_fs_and_decision() {
        let known = known_servers();
        assert!(known.iter().any(|s| s == "fs"));
        assert!(known.iter().any(|s| s == "decision"));
        assert_eq!(server_url("fs"), "http://127.0.0.1:8020");
    }
}
