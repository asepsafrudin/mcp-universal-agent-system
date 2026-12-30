//! Definisi & handler 17 tool `bridge` (kontrak dari `baselines/bridge.json`).

use serde_json::{Map, Value, json};

use crate::modules::bridge::{
    credentials as creds, gemini, gmail, mikrotik, pyutil, telegram, vision,
};
use crate::outcome::ToolOutcome;

const BRIDGE_BASELINE: &str = include_str!("../../../../../servers/tests/baselines/bridge.json");

pub fn list_tools() -> Result<Vec<Value>, String> {
    let document: Value = serde_json::from_str(BRIDGE_BASELINE).map_err(|err| err.to_string())?;
    document
        .get("tools")
        .and_then(Value::as_array)
        .cloned()
        .ok_or_else(|| "baseline bridge tidak memuat tools".to_string())
}

pub fn returns_text(name: &str) -> &'static str {
    match name {
        "bridge_status" => "Dict with per-provider status, conflicts, and env sources",
        "gemini_generate" => "Dict with status, text, model, credential_used",
        "gmail_get_message" => "Dict with subject, from, to, date, body_text",
        "gmail_list_messages" => "Dict with count and messages (id, subject, from, date, snippet)",
        "gmail_send_message" => "Dict with status, id, thread_id",
        "mikrotik_export_config" => "Dict with status and stdout (configuration text)",
        "mikrotik_get_identity" => "Dict with status and data.name",
        "mikrotik_get_interfaces" => "Dict with status and data (array of interfaces)",
        "mikrotik_get_ip_addresses" => "Dict with status and data (array of addresses)",
        "mikrotik_get_system_resource" => {
            "Dict with status and data (version, uptime, cpu-load, free-memory)"
        }
        "mikrotik_ping" => "Dict with status and data (sent, received, packet-loss)",
        "mikrotik_run_rest" => "Dict with status and data",
        "mikrotik_ssh_command" => "Dict with status, stdout, stderr, exit_status",
        "telegram_get_me" => "Dict with status, id, username",
        "telegram_get_updates" => "Dict with count and updates array",
        "telegram_send_message" => "Dict with status, message_id, chat_id",
        "vision_ocr" => "Dict with status, text, annotation_count, blocks",
        _ => "",
    }
}

fn py_str(value: &Value) -> String {
    match value {
        Value::String(text) => text.clone(),
        other => pyutil::repr_value(other),
    }
}

fn provider_result(
    result: Value,
    success_status: &str,
    default_error: &str,
    default_code: &str,
) -> ToolOutcome {
    let status = result.get("status").and_then(Value::as_str).unwrap_or("");
    if status == success_status {
        return ToolOutcome::success(result);
    }
    let error = match result.get("error") {
        Some(Value::String(text)) => Some(text.clone()),
        Some(Value::Null) => None,
        Some(other) => Some(other.to_string()),
        None => Some(default_error.to_string()),
    };
    let error_code = match result.get("error_code") {
        Some(Value::String(code)) => Some(code.clone()),
        Some(_) => None,
        None => Some(default_code.to_string()),
    };
    ToolOutcome {
        success: false,
        data: None,
        error,
        error_code,
        context: None,
    }
}

fn static_status() -> Map<String, Value> {
    let inv = creds::inventory();
    let mut map = Map::new();
    for key in [
        "providers",
        "conflicts",
        "process_env_shadowed",
        "env_override_enabled",
    ] {
        map.insert(
            key.to_string(),
            inv.get(key).cloned().unwrap_or(Value::Null),
        );
    }
    map.insert("gemini_model".to_string(), json!(gemini::default_model()));
    map.insert(
        "gmail_token_configured".to_string(),
        json!(gmail::has_token()),
    );
    map.insert(
        "vision_auth_configured".to_string(),
        json!(vision::auth_configured()),
    );
    map.insert(
        "mikrotik_profiles".to_string(),
        Value::Object(mikrotik::profiles_configured()),
    );
    map.insert(
        "env_sources".to_string(),
        inv.get("env_sources").cloned().unwrap_or(Value::Null),
    );
    map
}

fn probe_gemini() -> Value {
    let result = gemini::generate("ping", None, 8, 0.0);
    if result.get("status").and_then(Value::as_str) == Some("ok") {
        json!({
            "ok": true,
            "credential_used": result.get("credential_used").cloned().unwrap_or(Value::Null),
        })
    } else {
        json!({
            "ok": false,
            "error_code": result.get("error_code").cloned().unwrap_or(json!("gemini_error")),
            "attempts": result.get("attempts").cloned().unwrap_or(json!([])),
        })
    }
}

fn probe_telegram() -> Value {
    let result = telegram::get_me();
    if result.get("status").and_then(Value::as_str) == Some("ok") {
        json!({
            "ok": true,
            "bot_username": result.get("username").cloned().unwrap_or(Value::Null),
        })
    } else {
        json!({
            "ok": false,
            "error_code": result.get("error_code").cloned().unwrap_or(Value::Null),
        })
    }
}

fn probe_mikrotik(profile: &str) -> Value {
    let overrides = mikrotik::Overrides {
        router: Some(profile.to_string()),
        ..Default::default()
    };
    let result = mikrotik::get_identity(&overrides);
    if result.get("status").and_then(Value::as_str) == Some("ok") {
        let empty = json!({});
        let data = result
            .get("data")
            .filter(|value| pyutil::truthy(value))
            .unwrap_or(&empty);
        let identity = if data.is_object() {
            data.get("name").cloned().unwrap_or(Value::Null)
        } else {
            Value::Null
        };
        json!({"ok": true, "identity": identity})
    } else {
        json!({
            "ok": false,
            "error_code": result.get("error_code").cloned().unwrap_or(Value::Null),
        })
    }
}

fn bridge_status(map: &Map<String, Value>) -> Value {
    let mut status = static_status();
    let probe = map.get("probe").map(pyutil::truthy).unwrap_or(false);
    if probe {
        let mut probes = Map::new();
        let providers = status
            .get("providers")
            .and_then(Value::as_object)
            .cloned()
            .unwrap_or_default();
        let configured = |name: &str| {
            providers
                .get(name)
                .and_then(|provider| provider.get("configured"))
                .and_then(Value::as_bool)
                .unwrap_or(false)
        };
        if configured("telegram") {
            probes.insert("telegram".to_string(), probe_telegram());
        }
        if configured("gemini") {
            probes.insert("gemini".to_string(), probe_gemini());
        }
        if let Some(profiles) = status
            .get("mikrotik_profiles")
            .and_then(Value::as_object)
            .cloned()
        {
            for (profile, ready) in profiles {
                if ready.as_bool().unwrap_or(false) {
                    probes.insert(profile.clone(), probe_mikrotik(&profile));
                }
            }
        }
        status.insert("probes".to_string(), Value::Object(probes));
    }
    let mut out = Map::new();
    out.insert("status".to_string(), json!("ok"));
    for (key, value) in status {
        out.insert(key, value);
    }
    Value::Object(out)
}

fn dispatch_inner(name: &str, map: &Map<String, Value>) -> Result<ToolOutcome, ToolOutcome> {
    match name {
        "bridge_status" => Ok(ToolOutcome::success(bridge_status(map))),
        "gemini_generate" => {
            let Some(prompt) = map.get("prompt").filter(|value| pyutil::truthy(value)) else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: prompt",
                    "MISSING_PARAMETERS",
                ));
            };
            let prompt = py_str(prompt);
            let model = match map.get("model") {
                None | Some(Value::Null) => None,
                Some(Value::String(text)) => Some(text.clone()),
                Some(other) => Some(py_str(other)),
            };
            let max_tokens = pyutil::int_or_default(map, "max_tokens", 1024)?;
            let temperature = pyutil::float_or_default(map, "temperature", 0.7)?;
            let result = gemini::generate(&prompt, model.as_deref(), max_tokens, temperature);
            Ok(provider_result(
                result,
                "ok",
                "Gemini generation failed",
                "GEMINI_ERROR",
            ))
        }
        "gmail_list_messages" => {
            let max_results = pyutil::int_or_default(map, "max_results", 10)?;
            let query = match map.get("query") {
                Some(value) if pyutil::truthy(value) => py_str(value),
                _ => String::new(),
            };
            let result = gmail::list_messages(max_results, &query);
            Ok(provider_result(
                result,
                "ok",
                "Gmail list failed",
                "GMAIL_ERROR",
            ))
        }
        "gmail_get_message" => {
            let Some(message_id) = map.get("message_id").filter(|value| pyutil::truthy(value))
            else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: message_id",
                    "MISSING_PARAMETERS",
                ));
            };
            let message_id = py_str(message_id);
            let result = gmail::get_message(&message_id);
            Ok(provider_result(
                result,
                "ok",
                "Gmail get failed",
                "GMAIL_ERROR",
            ))
        }
        "gmail_send_message" => {
            let to = map.get("to").filter(|value| pyutil::truthy(value));
            let subject = map.get("subject").filter(|value| pyutil::truthy(value));
            let body = map.get("body").filter(|value| !value.is_null());
            let (Some(to), Some(subject), Some(body)) = (to, subject, body) else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameters: to, subject, body",
                    "MISSING_PARAMETERS",
                ));
            };
            let result = gmail::send_message(&py_str(to), &py_str(subject), &py_str(body));
            Ok(provider_result(
                result,
                "sent",
                "Gmail send failed",
                "GMAIL_ERROR",
            ))
        }
        "mikrotik_export_config" => {
            let overrides = mikrotik::Overrides::from_payload(map);
            Ok(provider_result(
                mikrotik::export_config(&overrides),
                "ok",
                "MikroTik request failed",
                "MIKROTIK_ERROR",
            ))
        }
        "mikrotik_get_identity" => {
            let overrides = mikrotik::Overrides::from_payload(map);
            Ok(provider_result(
                mikrotik::get_identity(&overrides),
                "ok",
                "MikroTik request failed",
                "MIKROTIK_ERROR",
            ))
        }
        "mikrotik_get_system_resource" => {
            let overrides = mikrotik::Overrides::from_payload(map);
            Ok(provider_result(
                mikrotik::get_system_resource(&overrides),
                "ok",
                "MikroTik request failed",
                "MIKROTIK_ERROR",
            ))
        }
        "mikrotik_get_interfaces" => {
            let overrides = mikrotik::Overrides::from_payload(map);
            Ok(provider_result(
                mikrotik::get_interfaces(&overrides),
                "ok",
                "MikroTik request failed",
                "MIKROTIK_ERROR",
            ))
        }
        "mikrotik_get_ip_addresses" => {
            let overrides = mikrotik::Overrides::from_payload(map);
            Ok(provider_result(
                mikrotik::get_ip_addresses(&overrides),
                "ok",
                "MikroTik request failed",
                "MIKROTIK_ERROR",
            ))
        }
        "mikrotik_ping" => {
            let Some(host) = map.get("host").filter(|value| pyutil::truthy(value)) else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: host",
                    "MISSING_PARAMETERS",
                ));
            };
            let host = py_str(host);
            let count = pyutil::int_or_default(map, "count", 4)?;
            let overrides = mikrotik::Overrides::from_payload(map);
            Ok(provider_result(
                mikrotik::ping(&host, count, &overrides),
                "ok",
                "MikroTik request failed",
                "MIKROTIK_ERROR",
            ))
        }
        "mikrotik_run_rest" => {
            let Some(path) = map.get("path").filter(|value| pyutil::truthy(value)) else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: path",
                    "MISSING_PARAMETERS",
                ));
            };
            let path = py_str(path);
            let method = match map.get("method") {
                Some(value) if pyutil::truthy(value) => py_str(value),
                _ => "GET".to_string(),
            };
            let params = map.get("params").filter(|value| !value.is_null());
            let json_body = map.get("json_body").filter(|value| !value.is_null());
            let overrides = mikrotik::Overrides::from_payload(map);
            Ok(provider_result(
                mikrotik::rest_request(&method, &path, params, json_body, &overrides),
                "ok",
                "MikroTik request failed",
                "MIKROTIK_ERROR",
            ))
        }
        "mikrotik_ssh_command" => {
            let Some(command) = map.get("command").filter(|value| pyutil::truthy(value)) else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: command",
                    "MISSING_PARAMETERS",
                ));
            };
            let command = py_str(command);
            let timeout = pyutil::float_or_default(map, "timeout", 20.0)?;
            let overrides = mikrotik::Overrides::from_payload(map);
            Ok(provider_result(
                mikrotik::ssh_command(&command, timeout, &overrides),
                "ok",
                "MikroTik request failed",
                "MIKROTIK_ERROR",
            ))
        }
        "telegram_get_me" => Ok(provider_result(
            telegram::get_me(),
            "ok",
            "Telegram getMe failed",
            "TELEGRAM_ERROR",
        )),
        "telegram_get_updates" => {
            let limit = pyutil::int_or_default(map, "limit", 10)?;
            Ok(provider_result(
                telegram::get_updates(limit),
                "ok",
                "Telegram updates failed",
                "TELEGRAM_ERROR",
            ))
        }
        "telegram_send_message" => {
            let Some(text) = map.get("text").filter(|value| pyutil::truthy(value)) else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: text",
                    "MISSING_PARAMETERS",
                ));
            };
            let text = py_str(text);
            let chat_id = map.get("chat_id").filter(|value| !value.is_null());
            Ok(provider_result(
                telegram::send_message(&text, chat_id),
                "sent",
                "Telegram send failed",
                "TELEGRAM_ERROR",
            ))
        }
        "vision_ocr" => {
            let Some(image_path) = map.get("image_path").filter(|value| pyutil::truthy(value))
            else {
                return Ok(ToolOutcome::failure(
                    "Missing required parameter: image_path",
                    "MISSING_PARAMETERS",
                ));
            };
            let image_path = py_str(image_path);
            let feature = match map.get("feature") {
                Some(value) if pyutil::truthy(value) => py_str(value),
                _ => "TEXT_DETECTION".to_string(),
            };
            Ok(provider_result(
                vision::ocr(&image_path, &feature),
                "ok",
                "Vision OCR failed",
                "VISION_ERROR",
            ))
        }
        other => Ok(ToolOutcome::failure(
            format!("Tool '{other}' not found"),
            "TOOL_NOT_FOUND",
        )),
    }
}

pub fn bridge_stats(namespace: Option<&str>) -> Result<Value, String> {
    let _ = namespace; // bridge tidak punya namespace seperti memory/knowledge
    let inv = creds::inventory();
    let providers = inv
        .get("providers")
        .and_then(Value::as_object)
        .cloned()
        .unwrap_or_default();
    let mut total = 0;
    for (_name, provider) in &providers {
        if provider
            .get("configured")
            .and_then(Value::as_bool)
            .unwrap_or(false)
        {
            total += 1;
        }
    }
    Ok(json!({
        "success": true,
        "total": total,
        "by_provider": providers,
    }))
}

pub fn dispatch(name: &str, arguments: &Value) -> ToolOutcome {
    let empty = Map::new();
    let map = arguments.as_object().unwrap_or(&empty);
    match dispatch_inner(name, map) {
        Ok(outcome) => outcome,
        Err(outcome) => outcome,
    }
}
