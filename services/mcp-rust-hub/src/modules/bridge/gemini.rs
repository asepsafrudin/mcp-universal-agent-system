//! Port `servers/bridge/tools/gemini.py`: Google Gemini via REST, API key di
//! header `x-goog-api-key` (tidak pernah di URL), semua error melalui `scrub()`.

use std::env;
use std::time::Duration;

use serde_json::{Value, json};

use crate::modules::bridge::credentials as creds;
use crate::modules::bridge::pyutil;

const DEFAULT_BASE: &str = "https://generativelanguage.googleapis.com/v1beta/models";
const DEFAULT_MODEL: &str = "gemini-2.5-flash";
const REQUEST_TIMEOUT_SECS: u64 = 60;
const KEY_CANDIDATES: [&str; 3] = ["GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_VISION_API_KEY"];

fn api_base() -> String {
    match env::var("BRIDGE_GEMINI_API_BASE") {
        Ok(value) if !value.is_empty() => value,
        _ => DEFAULT_BASE.to_string(),
    }
}

pub fn default_model() -> String {
    let configured = creds::get("GEMINI_MODEL");
    if configured.is_empty() {
        DEFAULT_MODEL.to_string()
    } else {
        configured
    }
}

fn candidate_keys() -> Vec<(&'static str, String)> {
    KEY_CANDIDATES
        .iter()
        .filter_map(|name| creds::resolve(name).map(|(value, _)| (*name, value)))
        .collect()
}

fn generate_once(
    prompt: &str,
    model: &str,
    api_key: &str,
    max_tokens: i64,
    temperature: f64,
) -> (bool, Value) {
    let url = format!("{}/{model}:generateContent", api_base());
    let payload = json!({
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "maxOutputTokens": max_tokens,
            "temperature": temperature,
        },
    });
    let client = match reqwest::blocking::Client::builder()
        .timeout(Duration::from_secs(REQUEST_TIMEOUT_SECS))
        .build()
    {
        Ok(client) => client,
        Err(err) => {
            return (
                false,
                json!({"error": creds::scrub(&format!("Gemini request failed: {err}")), "kind": "network"}),
            );
        }
    };
    let response = match client
        .post(&url)
        .header("x-goog-api-key", api_key)
        .header("Content-Type", "application/json")
        .json(&payload)
        .send()
    {
        Ok(response) => response,
        Err(err) => {
            return (
                false,
                json!({"error": creds::scrub(&format!("Gemini request failed: {err}")), "kind": "network"}),
            );
        }
    };

    let status = response.status().as_u16();
    let text = response.text().unwrap_or_default();
    if status == 401 || status == 403 {
        return (
            false,
            json!({"error": creds::scrub(&pyutil::chars_prefix(&text, 300)), "kind": "auth"}),
        );
    }
    if status == 404 {
        return (
            false,
            json!({"error": creds::scrub(&pyutil::chars_prefix(&text, 300)), "kind": "model_not_found"}),
        );
    }
    if status != 200 {
        return (
            false,
            json!({
                "error": creds::scrub(&pyutil::chars_prefix(&text, 300)),
                "kind": "http_error",
                "status": status,
            }),
        );
    }
    let Ok(data) = serde_json::from_str::<Value>(&text) else {
        return (
            false,
            json!({"error": "Gemini returned a non-JSON response", "kind": "bad_response"}),
        );
    };
    let empty_candidates: Vec<Value> = Vec::new();
    let candidates = data
        .get("candidates")
        .and_then(Value::as_array)
        .unwrap_or(&empty_candidates);
    if candidates.is_empty() {
        let finish_reason = data
            .get("promptFeedback")
            .and_then(|feedback| feedback.get("blockReason"))
            .cloned()
            .unwrap_or(Value::Null);
        return (
            false,
            json!({
                "error": "No candidates returned",
                "kind": "empty",
                "finish_reason": finish_reason,
            }),
        );
    }
    let first = &candidates[0];
    let mut text_out = String::new();
    if let Some(parts) = first
        .get("content")
        .and_then(|content| content.get("parts"))
        .and_then(Value::as_array)
    {
        for part in parts {
            if let Some(piece) = part.get("text").and_then(Value::as_str) {
                text_out.push_str(piece);
            }
        }
    }
    let finish_reason = first.get("finishReason").cloned().unwrap_or(Value::Null);
    (
        true,
        json!({
            "text": text_out,
            "model": model,
            "finish_reason": finish_reason,
        }),
    )
}

pub fn generate(prompt: &str, model: Option<&str>, max_tokens: i64, temperature: f64) -> Value {
    let candidates = candidate_keys();
    if candidates.is_empty() {
        return json!({
            "status": "error",
            "error": "No Gemini credential configured. Set GEMINI_API_KEY or GOOGLE_API_KEY in config/env/.env.ai.",
            "error_code": "credential_missing",
            "candidates_tried": KEY_CANDIDATES,
        });
    }

    let model_name = match model {
        Some(value) if !value.is_empty() => value.to_string(),
        _ => default_model(),
    };
    let mut attempts: Vec<Value> = Vec::new();
    for (name, value) in &candidates {
        let (ok, payload) = generate_once(prompt, &model_name, value, max_tokens, temperature);
        if ok {
            return json!({
                "status": "ok",
                "text": payload.get("text").cloned().unwrap_or(Value::Null),
                "model": payload.get("model").cloned().unwrap_or(Value::Null),
                "finish_reason": payload.get("finish_reason").cloned().unwrap_or(Value::Null),
                "credential_used": name,
                "attempts": attempts,
            });
        }
        let kind = payload
            .get("kind")
            .and_then(Value::as_str)
            .unwrap_or("error");
        attempts.push(json!({"credential": name, "kind": kind}));
    }

    let tried_names: Vec<&str> = candidates.iter().map(|(name, _)| *name).collect();
    let attempts_repr = pyutil::repr_value(&Value::Array(attempts.clone()));
    let error = format!(
        "All configured Gemini credentials failed. Model '{}' tried with {}. Failure kinds: {}. Verify the key is a Google AI Studio (Generative Language) key and that the model name is available.",
        model_name,
        pyutil::repr_str_list(&tried_names),
        attempts_repr
    );
    json!({
        "status": "error",
        "error": error,
        "error_code": "all_credentials_failed",
        "model": model_name,
        "attempts": attempts,
    })
}
