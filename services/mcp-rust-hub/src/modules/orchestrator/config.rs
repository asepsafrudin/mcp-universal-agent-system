//! Orchestrator configuration — downstream server registry.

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
