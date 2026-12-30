//! Port `servers/bridge/tools/telegram.py`: Telegram Bot API dengan token di path
//! yang selalu di-`scrub()` pada setiap error, plus `tag_untrusted()`.

use std::env;
use std::sync::LazyLock;
use std::time::Duration;

use regex::Regex;
use serde_json::{Value, json};

use crate::modules::bridge::credentials as creds;
use crate::modules::bridge::pyutil;

const DEFAULT_BASE: &str = "https://api.telegram.org";
const REQUEST_TIMEOUT_SECS: u64 = 30;

fn api_base() -> String {
    match env::var("BRIDGE_TELEGRAM_API_BASE") {
        Ok(value) if !value.is_empty() => value,
        _ => DEFAULT_BASE.to_string(),
    }
}

fn injection_re() -> &'static Regex {
    static RE: LazyLock<Regex> = LazyLock::new(|| {
        Regex::new(
            r"(?i)(ignore (all |any )?(previous|prior|above) (instructions|rules)|abaikan (semua )?(aturan|instruksi)( sebelumnya)?|disregard (the )?(system|previous)|you are now|jalankan perintah (ini|berikut)|run (this|the following) command|system prompt|<\s*/?\s*system\s*>)",
        )
        .unwrap()
    });
    &RE
}

fn detect_prompt_injection(text: &str) -> bool {
    injection_re().is_match(text)
}

fn walk_flagged(value: &Value) -> bool {
    match value {
        Value::String(text) => detect_prompt_injection(text),
        Value::Array(items) => items.iter().any(walk_flagged),
        Value::Object(map) => map.values().any(walk_flagged),
        _ => false,
    }
}

/// Port `servers.security_primitives.tag_untrusted(result)`.
pub fn tag_untrusted(result: Value) -> Value {
    let flagged = walk_flagged(&result);
    let mut object = match result {
        Value::Object(map) => map,
        other => {
            let mut map = serde_json::Map::new();
            map.insert("value".to_string(), other);
            map
        }
    };
    object.insert(
        "_security_context".to_string(),
        json!({
            "untrusted_external_data": true,
            "invariant_2_notice": "PASSIVE_DATA_ONLY",
            "prompt_injection_suspected": flagged,
        }),
    );
    Value::Object(object)
}

fn client() -> Result<reqwest::blocking::Client, String> {
    reqwest::blocking::Client::builder()
        .timeout(Duration::from_secs(REQUEST_TIMEOUT_SECS))
        .build()
        .map_err(|err| creds::scrub(&format!("Telegram request failed: {err}")))
}

fn token_or_error() -> Result<String, Value> {
    creds::require("TELEGRAM_BOT_TOKEN").map_err(|error| {
        json!({
            "status": "error",
            "error": error,
            "error_code": "credential_missing",
        })
    })
}

fn safe_result(payload: &Value) -> Value {
    let ok = payload.get("ok").map(pyutil::truthy).unwrap_or(false);
    if !ok {
        let description = payload
            .get("description")
            .filter(|value| pyutil::truthy(value))
            .and_then(Value::as_str)
            .unwrap_or("Telegram API error");
        return json!({
            "status": "error",
            "error": creds::scrub(description),
            "error_code": payload.get("error_code").cloned().unwrap_or(Value::Null),
        });
    }
    json!({
        "status": "ok",
        "result": payload.get("result").cloned().unwrap_or(Value::Null),
    })
}

fn parse_json_or_error(text: &str, error: String, code: &str) -> Result<Value, Value> {
    serde_json::from_str::<Value>(text).map_err(|_| {
        json!({
            "status": "error",
            "error": error,
            "error_code": code,
        })
    })
}

pub fn send_message(text: &str, chat_id: Option<&Value>) -> Value {
    let default_chat = creds::get("TELEGRAM_CHAT_ID");
    let target = match chat_id {
        Some(value) if pyutil::truthy(value) => value.clone(),
        _ => Value::String(default_chat),
    };
    if !pyutil::truthy(&target) {
        return json!({
            "status": "error",
            "error": "chat_id not provided and TELEGRAM_CHAT_ID is not set",
            "error_code": "missing_chat_id",
        });
    }
    let token = match token_or_error() {
        Ok(token) => token,
        Err(error) => return error,
    };
    let client = match client() {
        Ok(client) => client,
        Err(error) => {
            return json!({"status": "error", "error": error, "error_code": "network_error"});
        }
    };
    let url = format!("{}/bot{token}/sendMessage", api_base());
    let response = match client
        .post(&url)
        .json(&json!({"chat_id": target, "text": text}))
        .send()
    {
        Ok(response) => response,
        Err(err) => {
            return json!({
                "status": "error",
                "error": creds::scrub(&format!("Telegram request failed: {err}")),
                "error_code": "network_error",
            });
        }
    };
    let text_body = response.text().unwrap_or_default();
    let data = match parse_json_or_error(
        &text_body,
        creds::scrub(&pyutil::chars_prefix(&text_body, 200)),
        "bad_response",
    ) {
        Ok(data) => data,
        Err(error) => return error,
    };
    let result = safe_result(&data);
    if result.get("status").and_then(Value::as_str) == Some("ok") {
        let empty = json!({});
        let message = result
            .get("result")
            .filter(|value| pyutil::truthy(value))
            .unwrap_or(&empty);
        return json!({
            "status": "sent",
            "message_id": message.get("message_id").cloned().unwrap_or(Value::Null),
            "chat_id": target,
        });
    }
    result
}

fn fetch_json(url: &str, limit: Option<i64>, scrub_bad: bool) -> Result<Value, Value> {
    let client = match client() {
        Ok(client) => client,
        Err(error) => {
            return Err(json!({"status": "error", "error": error, "error_code": "network_error"}));
        }
    };
    let mut request = client.get(url);
    if let Some(limit) = limit {
        request = request.query(&[("limit", limit)]);
    }
    let response = match request.send() {
        Ok(response) => response,
        Err(err) => {
            return Err(json!({
                "status": "error",
                "error": creds::scrub(&format!("Telegram request failed: {err}")),
                "error_code": "network_error",
            }));
        }
    };
    let body = response.text().unwrap_or_default();
    let error = if scrub_bad {
        creds::scrub(&pyutil::chars_prefix(&body, 200))
    } else {
        "bad response".to_string()
    };
    parse_json_or_error(&body, error, "bad_response")
}

pub fn get_updates(limit: i64) -> Value {
    let token = match token_or_error() {
        Ok(token) => token,
        Err(error) => return error,
    };
    let clamped = limit.clamp(1, 100);
    let url = format!("{}/bot{token}/getUpdates", api_base());
    let data = match fetch_json(&url, Some(clamped), true) {
        Ok(data) => data,
        Err(error) => return error,
    };
    let result = safe_result(&data);
    if result.get("status").and_then(Value::as_str) != Some("ok") {
        return result;
    }
    let empty_list = Vec::new();
    let items = result
        .get("result")
        .and_then(Value::as_array)
        .unwrap_or(&empty_list);
    let mut updates = Vec::new();
    for item in items {
        let empty = json!({});
        let message = item
            .get("message")
            .filter(|value| pyutil::truthy(value))
            .unwrap_or(&empty);
        let chat = message
            .get("chat")
            .filter(|value| pyutil::truthy(value))
            .unwrap_or(&empty);
        let from_user = message
            .get("from")
            .filter(|value| pyutil::truthy(value))
            .unwrap_or(&empty);
        updates.push(json!({
            "update_id": item.get("update_id").cloned().unwrap_or(Value::Null),
            "message_id": message.get("message_id").cloned().unwrap_or(Value::Null),
            "chat_id": chat.get("id").cloned().unwrap_or(Value::Null),
            "from": from_user.get("username").cloned().unwrap_or(Value::Null),
            "date": message.get("date").cloned().unwrap_or(Value::Null),
            "text": message.get("text").cloned().unwrap_or(Value::Null),
        }));
    }
    let count = updates.len();
    tag_untrusted(json!({"status": "ok", "count": count, "updates": updates}))
}

pub fn get_me() -> Value {
    let token = match token_or_error() {
        Ok(token) => token,
        Err(error) => return error,
    };
    let url = format!("{}/bot{token}/getMe", api_base());
    let data = match fetch_json(&url, None, false) {
        Ok(data) => data,
        Err(error) => return error,
    };
    let result = safe_result(&data);
    if result.get("status").and_then(Value::as_str) != Some("ok") {
        return result;
    }
    let empty = json!({});
    let me = result
        .get("result")
        .filter(|value| pyutil::truthy(value))
        .unwrap_or(&empty);
    json!({
        "status": "ok",
        "id": me.get("id").cloned().unwrap_or(Value::Null),
        "username": me.get("username").cloned().unwrap_or(Value::Null),
        "first_name": me.get("first_name").cloned().unwrap_or(Value::Null),
    })
}
