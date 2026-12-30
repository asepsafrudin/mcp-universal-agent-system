//! Tool keamanan modul `core`: `validate_path`, `validate_command`, `check_rate_limit`.

use std::collections::HashMap;
use std::sync::{Mutex, OnceLock};
use std::time::{SystemTime, UNIX_EPOCH};

use serde_json::{Value, json};

use crate::modules::core::pathguard::{AccessMode, SYSTEM_PREFIXES, is_safe_path, workspace_root};
use crate::modules::core::shell_tools::{ALLOWED_COMMANDS, validate_command_str};
use crate::outcome::ToolOutcome;

struct RateLimiter {
    requests: HashMap<String, Vec<f64>>,
}

impl RateLimiter {
    fn new() -> Self {
        Self {
            requests: HashMap::new(),
        }
    }

    fn check(&mut self, key: &str, max_requests: i64, window_seconds: i64) -> (bool, i64) {
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map(|d| d.as_secs_f64())
            .unwrap_or(0.0);
        let window_start = now - (window_seconds as f64);
        let entries = self.requests.entry(key.to_string()).or_default();
        entries.retain(|&t| t > window_start);
        if (entries.len() as i64) >= max_requests {
            (false, 0)
        } else {
            entries.push(now);
            let rem = (max_requests - (entries.len() as i64)).max(0);
            (true, rem)
        }
    }
}

fn rate_limiter() -> &'static Mutex<RateLimiter> {
    static RL: OnceLock<Mutex<RateLimiter>> = OnceLock::new();
    RL.get_or_init(|| Mutex::new(RateLimiter::new()))
}

pub fn validate_path(args: &Value) -> ToolOutcome {
    let Some(path) = args
        .get("path")
        .and_then(Value::as_str)
        .filter(|s| !s.is_empty())
    else {
        return ToolOutcome::failure("Missing required parameter: path", "MISSING_PARAMETERS");
    };
    let is_safe = is_safe_path(path, AccessMode::Read);
    let ws = workspace_root().to_string_lossy().into_owned();
    ToolOutcome::success(json!({
        "success": true,
        "path": path,
        "is_safe": is_safe,
        "allowed_prefixes": [ws, "/tmp"],
        "rejected_prefixes": SYSTEM_PREFIXES,
    }))
}

pub fn validate_command(args: &Value) -> ToolOutcome {
    let Some(command) = args
        .get("command")
        .and_then(Value::as_str)
        .filter(|s| !s.is_empty())
    else {
        return ToolOutcome::failure("Missing required parameter: command", "MISSING_PARAMETERS");
    };
    let (is_valid, err) = validate_command_str(command);
    let mut allowed: Vec<&str> = ALLOWED_COMMANDS.to_vec();
    allowed.sort_unstable();
    ToolOutcome::success(json!({
        "success": true,
        "command": command,
        "is_valid": is_valid,
        "error": if is_valid { Value::Null } else { Value::String(err) },
        "allowed_commands": allowed,
    }))
}

pub fn check_rate_limit(args: &Value) -> ToolOutcome {
    let Some(key) = args
        .get("key")
        .and_then(Value::as_str)
        .filter(|s| !s.is_empty())
    else {
        return ToolOutcome::failure("Missing required parameter: key", "MISSING_PARAMETERS");
    };
    let max_requests = args
        .get("max_requests")
        .and_then(Value::as_i64)
        .unwrap_or(100)
        .max(1);
    let window_seconds = args
        .get("window_seconds")
        .and_then(Value::as_i64)
        .unwrap_or(60)
        .max(1);
    let Ok(mut guard) = rate_limiter().lock() else {
        return ToolOutcome::failure("Rate limiter lock poisoned", "RATE_LIMIT_ERROR");
    };
    let (allowed, remaining) = guard.check(key, max_requests, window_seconds);
    ToolOutcome::success(json!({
        "success": true,
        "key": key,
        "allowed": allowed,
        "remaining": remaining,
        "max_requests": max_requests,
        "window_seconds": window_seconds,
    }))
}
