//! Port `servers/bridge/tools/vision.py`: Google Cloud Vision OCR dengan
//! service-account bearer token (JWT grant) atau fallback API key via header.

use std::env;
use std::fs;
use std::path::Path;
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use base64::Engine as _;
use base64::engine::general_purpose::STANDARD;
use jsonwebtoken::{Algorithm, EncodingKey, Header};
use serde::Serialize;
use serde_json::{Value, json};

use crate::modules::bridge::credentials as creds;
use crate::modules::bridge::pyutil;

const DEFAULT_ENDPOINT: &str = "https://vision.googleapis.com/v1/images:annotate";
const VISION_SCOPE: &str = "https://www.googleapis.com/auth/cloud-vision";
const REQUEST_TIMEOUT_SECS: u64 = 60;
const SUPPORTED_EXTENSIONS: [&str; 8] = [
    ".bmp", ".gif", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp",
];

fn endpoint() -> String {
    match env::var("BRIDGE_VISION_ENDPOINT") {
        Ok(value) if !value.is_empty() => value,
        _ => DEFAULT_ENDPOINT.to_string(),
    }
}

fn python_suffix(path: &Path) -> String {
    let Some(name) = path.file_name().and_then(|name| name.to_str()) else {
        return String::new();
    };
    match name.rfind('.') {
        Some(index) if index > 0 => name[index..].to_string(),
        _ => String::new(),
    }
}

fn service_account_path() -> Option<String> {
    let creds_dir = creds::get("GOOGLE_WORKSPACE_CREDENTIALS_PATH");
    let filename = creds::get("GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE");
    if !creds_dir.is_empty() && !filename.is_empty() {
        let candidate = Path::new(&creds_dir).join(&filename);
        if candidate.exists() {
            return Some(candidate.to_string_lossy().into_owned());
        }
    }
    let direct = creds::get("GOOGLE_VISION_CREDENTIALS_PATH");
    if !direct.is_empty() && Path::new(&direct).exists() {
        return Some(direct);
    }
    None
}

#[derive(Serialize)]
struct JwtClaims<'a> {
    iss: &'a str,
    scope: &'a str,
    aud: &'a str,
    iat: u64,
    exp: u64,
}

fn service_account_token() -> Result<String, String> {
    let Some(path) = service_account_path() else {
        return Err(
            "No Vision credential available. Set GOOGLE_VISION_API_KEY, or GOOGLE_WORKSPACE_CREDENTIALS_PATH + GOOGLE_WORKSPACE_SERVICE_ACCOUNT_FILE."
                .to_string(),
        );
    };
    let raw = fs::read_to_string(&path)
        .map_err(|err| creds::scrub(&format!("Failed to obtain Vision access token: {err}")))?;
    let document: Value = serde_json::from_str(&raw)
        .map_err(|err| creds::scrub(&format!("Failed to obtain Vision access token: {err}")))?;
    let client_email = document
        .get("client_email")
        .and_then(Value::as_str)
        .unwrap_or("");
    let private_key = document
        .get("private_key")
        .and_then(Value::as_str)
        .unwrap_or("");
    let token_uri = document
        .get("token_uri")
        .and_then(Value::as_str)
        .unwrap_or("https://oauth2.googleapis.com/token");

    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_secs())
        .unwrap_or(0);
    let claims = JwtClaims {
        iss: client_email,
        scope: VISION_SCOPE,
        aud: token_uri,
        iat: now,
        exp: now + 3600,
    };
    let key = EncodingKey::from_rsa_pem(private_key.as_bytes())
        .map_err(|err| creds::scrub(&format!("Failed to obtain Vision access token: {err}")))?;
    let assertion = jsonwebtoken::encode(&Header::new(Algorithm::RS256), &claims, &key)
        .map_err(|err| creds::scrub(&format!("Failed to obtain Vision access token: {err}")))?;
    let client = reqwest::blocking::Client::builder()
        .timeout(Duration::from_secs(REQUEST_TIMEOUT_SECS))
        .build()
        .map_err(|err| creds::scrub(&format!("Failed to obtain Vision access token: {err}")))?;
    let response = client
        .post(token_uri)
        .form(&[
            ("grant_type", "urn:ietf:params:oauth:grant-type:jwt-bearer"),
            ("assertion", assertion.as_str()),
        ])
        .send()
        .map_err(|err| creds::scrub(&format!("Failed to obtain Vision access token: {err}")))?;
    let status = response.status();
    let text = response.text().unwrap_or_default();
    if !status.is_success() {
        return Err(creds::scrub(&format!(
            "Failed to obtain Vision access token: HTTP {}: {}",
            status.as_u16(),
            pyutil::chars_prefix(&text, 300)
        )));
    }
    let payload: Value = serde_json::from_str(&text)
        .map_err(|err| creds::scrub(&format!("Failed to obtain Vision access token: {err}")))?;
    payload
        .get("access_token")
        .and_then(Value::as_str)
        .map(str::to_string)
        .ok_or_else(|| creds::scrub("Failed to obtain Vision access token: missing access_token"))
}

/// `(headers, auth_mode)` atau pesan VisionError.
fn resolve_auth() -> Result<(Vec<(String, String)>, String), String> {
    match service_account_token() {
        Ok(token) => Ok((
            vec![("Authorization".to_string(), format!("Bearer {token}"))],
            "service_account".to_string(),
        )),
        Err(service_account_error) => {
            let api_key = creds::get("GOOGLE_VISION_API_KEY");
            if !api_key.is_empty() {
                Ok((
                    vec![("X-Goog-Api-Key".to_string(), api_key)],
                    "api_key_header".to_string(),
                ))
            } else {
                Err(service_account_error)
            }
        }
    }
}

fn py_str_value(value: Option<&Value>, default: &str) -> String {
    match value {
        None => default.to_string(),
        Some(Value::Null) => "None".to_string(),
        Some(Value::String(text)) => text.clone(),
        Some(Value::Bool(flag)) => {
            if *flag {
                "True".to_string()
            } else {
                "False".to_string()
            }
        }
        Some(other) => other.to_string(),
    }
}

pub fn ocr(image_path: &str, feature: &str) -> Value {
    let path = Path::new(image_path);
    if !path.exists() {
        return json!({
            "status": "error",
            "error": format!("File not found: {image_path}"),
            "error_code": "file_not_found",
        });
    }
    let suffix = python_suffix(path);
    if !SUPPORTED_EXTENSIONS
        .iter()
        .any(|allowed| *allowed == suffix.to_lowercase())
    {
        let allowed = format!("Allowed: {}", pyutil::repr_str_list(&SUPPORTED_EXTENSIONS));
        return json!({
            "status": "error",
            "error": format!("Unsupported extension '{suffix}'. {allowed}"),
            "error_code": "unsupported_file_type",
        });
    }
    let (headers, auth_mode) = match resolve_auth() {
        Ok(auth) => auth,
        Err(error) => {
            return json!({
                "status": "error",
                "error": error,
                "error_code": "credential_missing",
            });
        }
    };
    let Ok(bytes) = fs::read(path) else {
        return json!({
            "status": "error",
            "error": format!("File not found: {image_path}"),
            "error_code": "file_not_found",
        });
    };
    let encoded = STANDARD.encode(bytes);
    let payload = json!({
        "requests": [{
            "image": {"content": encoded},
            "features": [{"type": feature, "maxResults": 50}],
        }],
    });
    let client = match reqwest::blocking::Client::builder()
        .timeout(Duration::from_secs(REQUEST_TIMEOUT_SECS))
        .build()
    {
        Ok(client) => client,
        Err(err) => {
            return json!({
                "status": "error",
                "error": creds::scrub(&format!("Vision request failed: {err}")),
                "error_code": "network_error",
            });
        }
    };
    let mut request = client
        .post(endpoint())
        .header("Content-Type", "application/json");
    for (name, value) in headers {
        request = request.header(name, value);
    }
    let response = match request.json(&payload).send() {
        Ok(response) => response,
        Err(err) => {
            return json!({
                "status": "error",
                "error": creds::scrub(&format!("Vision request failed: {err}")),
                "error_code": "network_error",
            });
        }
    };
    let status = response.status().as_u16();
    let text = response.text().unwrap_or_default();
    if status != 200 {
        return json!({
            "status": "error",
            "error": creds::scrub(&pyutil::chars_prefix(&text, 300)),
            "error_code": "vision_api_error",
            "http_status": status,
            "auth_mode": auth_mode,
        });
    }
    let Ok(data) = serde_json::from_str::<Value>(&text) else {
        return json!({
            "status": "error",
            "error": "Vision returned non-JSON response",
            "error_code": "bad_response",
        });
    };
    let empty_list: Vec<Value> = Vec::new();
    let responses = data
        .get("responses")
        .and_then(Value::as_array)
        .unwrap_or(&empty_list);
    if responses.is_empty() {
        return json!({
            "status": "error",
            "error": "Empty Vision response",
            "error_code": "empty_response",
        });
    }
    let first = &responses[0];
    if let Some(error_value) = first.get("error")
        && pyutil::truthy(error_value)
    {
        let message = py_str_value(error_value.get("message"), "Vision error");
        return json!({
            "status": "error",
            "error": creds::scrub(&message),
            "error_code": "vision_api_error",
            "auth_mode": auth_mode,
        });
    }
    let annotations = first
        .get("textAnnotations")
        .filter(|value| pyutil::truthy(value))
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_default();
    let full_text = annotations
        .first()
        .and_then(|annotation| annotation.get("description"))
        .and_then(Value::as_str)
        .unwrap_or("");
    let mut blocks = Vec::new();
    for annotation in annotations.iter().skip(1) {
        let polygon_vertices = annotation
            .get("boundingPoly")
            .filter(|value| pyutil::truthy(value))
            .and_then(|poly| poly.get("vertices"))
            .filter(|value| pyutil::truthy(value))
            .and_then(Value::as_array)
            .cloned()
            .unwrap_or_default();
        let polygon: Vec<Value> = polygon_vertices
            .iter()
            .map(|vertex| {
                json!({
                    "x": vertex.get("x").cloned().unwrap_or(Value::Null),
                    "y": vertex.get("y").cloned().unwrap_or(Value::Null),
                })
            })
            .collect();
        let text_piece = annotation
            .get("description")
            .and_then(Value::as_str)
            .unwrap_or("");
        blocks.push(json!({"text": text_piece, "polygon": polygon}));
    }
    blocks.truncate(50);
    json!({
        "status": "ok",
        "text": full_text,
        "annotation_count": annotations.len(),
        "blocks": blocks,
        "auth_mode": auth_mode,
    })
}

pub fn auth_configured() -> bool {
    if !creds::get("GOOGLE_VISION_API_KEY").is_empty() {
        return true;
    }
    service_account_path().is_some()
}
