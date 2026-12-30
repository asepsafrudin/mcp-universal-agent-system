//! Port `shared/embedding_client.py` — klien embedding Ollama (`/api/embed`
//! dengan fallback legacy `/api/embeddings`, sub-batch, dan pemotongan bertahap).

use std::env;
use std::fs;
use std::time::Duration;

use serde_json::{Value, json};

use crate::paths::repo_root;

const TRUNCATE_STEPS: [Option<usize>; 4] = [None, Some(800), Some(600), Some(400)];

fn yaml_lookup(raw: &str, key: &str) -> Option<String> {
    let document: Value = serde_yaml::from_str(raw).ok()?;
    let value = document.get(key)?;
    match value {
        Value::String(text) => Some(text.clone()),
        Value::Number(number) => Some(number.to_string()),
        Value::Bool(flag) => Some(flag.to_string()),
        _ => None,
    }
}

fn load_yaml_key(key: &str) -> Option<String> {
    let path = repo_root().join("config").join("ollama.yaml");
    let raw = fs::read_to_string(path).ok()?;
    yaml_lookup(&raw, key)
}

fn endpoint() -> String {
    env::var("OLLAMA_ENDPOINT")
        .ok()
        .filter(|value| !value.trim().is_empty())
        .or_else(|| load_yaml_key("ollama_endpoint"))
        .unwrap_or_else(|| "http://localhost:11434".to_string())
        .trim_end_matches('/')
        .to_string()
}

pub fn embedding_model() -> String {
    env::var("OLLAMA_EMBED_MODEL")
        .ok()
        .filter(|value| !value.trim().is_empty())
        .or_else(|| load_yaml_key("default_model"))
        .unwrap_or_else(|| "all-minilm".to_string())
}

fn timeout_seconds() -> f64 {
    env::var("OLLAMA_EMBED_TIMEOUT")
        .ok()
        .and_then(|value| value.parse::<f64>().ok())
        .or_else(|| load_yaml_key("timeout_seconds").and_then(|value| value.parse::<f64>().ok()))
        .unwrap_or(30.0)
}

fn max_batch_size() -> usize {
    env::var("OLLAMA_EMBED_BATCH_SIZE")
        .ok()
        .and_then(|value| value.parse::<usize>().ok())
        .or_else(|| load_yaml_key("embed_batch_size").and_then(|value| value.parse::<usize>().ok()))
        .unwrap_or(16)
        .max(1)
}

fn client(timeout: f64) -> Result<reqwest::blocking::Client, String> {
    reqwest::blocking::Client::builder()
        .no_proxy()
        .timeout(Duration::from_secs_f64(timeout.max(0.001)))
        .build()
        .map_err(|err| err.to_string())
}

fn error_from_payload(payload: &Value) -> Option<String> {
    let error = payload.get("error")?;
    match error {
        Value::Null => None,
        Value::Bool(false) => None,
        Value::String(text) if text.is_empty() => None,
        other => Some(format!("ollama_embed_error: {other}")),
    }
}

fn embed_batch(
    http: &reqwest::blocking::Client,
    texts: &[String],
    model: &str,
) -> Result<Option<Vec<Vec<f32>>>, String> {
    let url = format!("{}/api/embed", endpoint());
    let response = http
        .post(&url)
        .json(&json!({"model": model, "input": texts}))
        .send()
        .map_err(|err| err.to_string())?;
    if response.status().as_u16() == 404 {
        return Ok(None);
    }
    let status = response.status();
    let payload: Value = response.json().map_err(|err| err.to_string())?;
    if let Some(error) = error_from_payload(&payload) {
        return Err(error);
    }
    if !status.is_success() {
        return Err(format!(
            "ollama_embed_http_{}: {}",
            status.as_u16(),
            payload
        ));
    }
    let embeddings = payload
        .get("embeddings")
        .and_then(Value::as_array)
        .ok_or_else(|| "ollama_embed_missing_embeddings".to_string())?;
    let mut vectors: Vec<Vec<f32>> = Vec::with_capacity(embeddings.len());
    for item in embeddings {
        let array = item
            .as_array()
            .ok_or_else(|| "ollama_embed_invalid_vector".to_string())?;
        let vector: Vec<f32> = array
            .iter()
            .filter_map(|value| value.as_f64().map(|number| number as f32))
            .collect();
        vectors.push(vector);
    }
    if vectors.len() != texts.len() {
        return Err(format!(
            "ollama_embed_count_mismatch: diminta={} diterima={}",
            texts.len(),
            vectors.len()
        ));
    }
    Ok(Some(vectors))
}

fn embed_single_legacy(
    http: &reqwest::blocking::Client,
    text: &str,
    model: &str,
) -> Result<Vec<f32>, String> {
    let url = format!("{}/api/embeddings", endpoint());
    let response = http
        .post(&url)
        .json(&json!({"model": model, "prompt": text}))
        .send()
        .map_err(|err| err.to_string())?;
    let status = response.status();
    let payload: Value = response.json().map_err(|err| err.to_string())?;
    if let Some(error) = error_from_payload(&payload) {
        return Err(error);
    }
    if !status.is_success() {
        return Err(format!(
            "ollama_embeddings_http_{}: {}",
            status.as_u16(),
            payload
        ));
    }
    let vector = payload
        .get("embedding")
        .and_then(Value::as_array)
        .map(|items| {
            items
                .iter()
                .filter_map(|value| value.as_f64().map(|number| number as f32))
                .collect::<Vec<f32>>()
        })
        .unwrap_or_default();
    Ok(vector)
}

fn embed_via_embed_then_legacy(
    http: &reqwest::blocking::Client,
    text: &str,
    model: &str,
) -> Result<Vec<f32>, String> {
    let vectors = embed_batch(http, &[text.to_string()], model)?;
    if let Some(vectors) = vectors
        && let Some(first) = vectors.into_iter().next()
        && !first.is_empty()
    {
        return Ok(first);
    }
    embed_single_legacy(http, text, model)
}

fn truncate_chars(text: &str, limit: Option<usize>) -> String {
    match limit {
        None => text.to_string(),
        Some(limit) => text.chars().take(limit).collect(),
    }
}

fn embed_ladder(
    http: &reqwest::blocking::Client,
    text: &str,
    model: &str,
    legacy_only: bool,
) -> Result<Vec<f32>, String> {
    let mut last_error = String::from("no candidate");
    for limit in TRUNCATE_STEPS {
        let candidate = truncate_chars(text, limit);
        if candidate.trim().is_empty() {
            continue;
        }
        let result = if legacy_only {
            embed_single_legacy(http, &candidate, model)
        } else {
            embed_via_embed_then_legacy(http, &candidate, model)
        };
        match result {
            Ok(vector) => return Ok(vector),
            Err(error) => last_error = error,
        }
    }
    Err(format!("ollama_embed_failed: {last_error}"))
}

pub fn get_embeddings(texts: &[String]) -> Result<Vec<Vec<f32>>, String> {
    if texts.is_empty() {
        return Ok(Vec::new());
    }
    let model = embedding_model();
    let http = client(timeout_seconds())?;
    let batch_size = max_batch_size();
    let mut vectors: Vec<Vec<f32>> = Vec::with_capacity(texts.len());

    for window in texts.chunks(batch_size) {
        match embed_batch(&http, window, &model) {
            Ok(Some(part)) => vectors.extend(part),
            Ok(None) => {
                for text in window {
                    vectors.push(embed_ladder(&http, text, &model, true)?);
                }
            }
            Err(_error) => {
                for text in window {
                    vectors.push(embed_ladder(&http, text, &model, false)?);
                }
            }
        }
    }
    Ok(vectors)
}

pub fn get_embedding(text: &str) -> Option<Vec<f32>> {
    let vectors = get_embeddings(&[text.to_string()]).ok()?;
    vectors
        .into_iter()
        .next()
        .filter(|vector| !vector.is_empty())
}
