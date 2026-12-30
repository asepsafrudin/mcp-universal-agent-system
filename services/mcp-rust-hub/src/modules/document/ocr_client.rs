//! Klien OCR & VLM modul `document` — paritas `servers/document/tools/ocr_client.py`.

use std::path::Path;
use std::time::Duration;

use base64::Engine as _;
use serde_json::{Value, json};

use crate::modules::document::config::Config;
use crate::modules::document::doctr;
use crate::modules::document::ocr_worker::{self, WorkerError};
use crate::modules::document::pathguard;
use crate::modules::document::pdftext;
use crate::modules::document::pyutil::{py_str, py_truthy};
use crate::modules::document::tempfile::{TempFile, write_temp_file};

pub const STRUCTURE_MODE: &str = "layout";

pub const VLM_MODES: [&str; 2] = ["vision", "handwriting"];

pub const VLM_PROMPT_VISION: &str = "Transcribe ALL text in this document image exactly as it appears. Preserve line breaks and reading order. Output only the transcription.";
pub const VLM_PROMPT_HANDWRITING: &str = "This document contains handwriting, marginal notes or dispositions. Transcribe every handwritten and printed text exactly, preserving order. Output only the transcription.";

#[derive(Debug)]
pub struct ServiceOutcome {
    pub data: Value,
    pub engine: String,
}

#[derive(Debug)]
pub enum ServiceError {
    /// Setara `OcrServiceError`.
    Ocr(String),
    /// Exception lain (di Python menjadi `TOOL_EXCEPTION`).
    Unexpected(String),
}

pub fn vlm_prompt(mode: &str) -> &'static str {
    match mode {
        "handwriting" => VLM_PROMPT_HANDWRITING,
        _ => VLM_PROMPT_VISION,
    }
}

/// `resolve_input(image_path, image_base64)` — paritas `ocr_client.py:344-364`.
pub fn resolve_input(
    path_arg: Option<&Value>,
    b64_arg: Option<&Value>,
) -> Result<(String, Option<TempFile>), String> {
    if let Some(value) = b64_arg
        && py_truthy(value)
    {
        let encoded = py_str(value);
        let raw = decode_base64_lenient(&encoded)?;
        let tmp = write_temp_file(".png", &raw).map_err(|err| err.to_string())?;
        let path = tmp.path().to_string_lossy().into_owned();
        return Ok((path, Some(tmp)));
    }
    if let Some(value) = path_arg
        && py_truthy(value)
    {
        return Ok((py_str(value), None));
    }
    Err("Harus menyertakan image_path atau image_base64".to_string())
}

/// `base64.b64decode(validate=False)`: abai karakter non-alfabet, tambah padding.
fn decode_base64_lenient(encoded: &str) -> Result<Vec<u8>, String> {
    let filtered: String = encoded
        .chars()
        .filter(|ch| ch.is_ascii_alphanumeric() || matches!(ch, '+' | '/' | '='))
        .collect();
    let body = filtered.trim_end_matches('=');
    let rem = body.len() % 4;
    if rem == 1 {
        return Err(format!(
            "Invalid base64-encoded string: number of data characters ({}) cannot be 1 more than a multiple of 4",
            body.len()
        ));
    }
    let mut padded = body.to_string();
    if rem != 0 {
        for _ in 0..(4 - rem) {
            padded.push('=');
        }
    }
    base64::engine::general_purpose::STANDARD
        .decode(padded.as_bytes())
        .map_err(|err| format!("Invalid base64-encoded string: {err}"))
}

/// `local_fallback_text(path)` — paritas `shared.text_extractor.extract_text`
/// untuk ekstensi yang didukung tool `document`.
pub fn local_fallback_text(path: &str) -> String {
    let ext = pathguard::py_suffix(path).to_lowercase();
    match ext.as_str() {
        ".pdf" => match pdftext::extract_pdf_text(Path::new(path)) {
            Ok(text) => {
                if text.trim().is_empty() {
                    "[No text extracted from PDF]".to_string()
                } else {
                    text
                }
            }
            Err(err) => format!("[Extraction error: {err}]"),
        },
        ".docx" | ".doc" => {
            "[Extraction error: DOCX extraction is not supported in the Rust module]".to_string()
        }
        ".txt" | ".md" => match std::fs::read(path) {
            Ok(bytes) => match String::from_utf8(bytes) {
                Ok(text) => text,
                Err(err) => err
                    .into_bytes()
                    .iter()
                    .map(|byte| *byte as char)
                    .collect::<String>(),
            },
            Err(err) => format!("[Extraction error: {err}]"),
        },
        other => format!("[Unsupported file type: {other}]"),
    }
}

fn python_splitlines(text: &str) -> Vec<String> {
    let mut lines = Vec::new();
    let mut current = String::new();
    let mut chars = text.chars().peekable();
    while let Some(ch) = chars.next() {
        match ch {
            '\n' | '\x0b' | '\x0c' | '\x1c' | '\x1d' | '\x1e' | '\u{85}' | '\u{2028}'
            | '\u{2029}' => lines.push(std::mem::take(&mut current)),
            '\r' => {
                if chars.peek() == Some(&'\n') {
                    chars.next();
                }
                lines.push(std::mem::take(&mut current));
            }
            other => current.push(other),
        }
    }
    if !current.is_empty() {
        lines.push(current);
    }
    lines
}

fn is_py_whitespace(ch: char) -> bool {
    ch.is_whitespace() || matches!(ch, '\x1c'..='\x1f')
}

fn py_rstrip(text: &str) -> &str {
    text.trim_end_matches(is_py_whitespace)
}

fn py_strip(text: &str) -> &str {
    text.trim_matches(is_py_whitespace)
}

/// `layout_to_markdown(text)` — rstrip per baris, collapse `\n{3,}` → `\n\n`, strip.
pub fn layout_to_markdown(text: &str) -> String {
    let raw_lines = python_splitlines(text);
    let lines: Vec<&str> = raw_lines.iter().map(|line| py_rstrip(line)).collect();
    let cleaned = lines.join("\n");
    let mut collapsed = String::with_capacity(cleaned.len());
    let mut newline_run = 0usize;
    for ch in cleaned.chars() {
        if ch == '\n' {
            newline_run += 1;
            if newline_run <= 2 {
                collapsed.push(ch);
            }
        } else {
            newline_run = 0;
            collapsed.push(ch);
        }
    }
    py_strip(&collapsed).to_string()
}

/// `vlm_available()` — cek `GET {OLLAMA_URL}/api/tags`.
pub fn vlm_available(cfg: &Config) -> (bool, Vec<Value>) {
    let client = match reqwest::blocking::Client::builder()
        .timeout(Duration::from_secs(3))
        .build()
    {
        Ok(client) => client,
        Err(_) => return (false, Vec::new()),
    };
    let url = format!("{}/api/tags", cfg.ollama_url);
    let response = match client.get(&url).send() {
        Ok(response) if response.status().is_success() => response,
        Ok(_) => return (false, Vec::new()),
        Err(err) => {
            tracing::warn!(error = %err, "vlm_backend_unreachable");
            return (false, Vec::new());
        }
    };
    let body = match response.text() {
        Ok(body) => body,
        Err(_) => return (false, Vec::new()),
    };
    let parsed: Value = match serde_json::from_str(&body) {
        Ok(value) => value,
        Err(_) => return (false, Vec::new()),
    };
    let mut models: Vec<Value> = Vec::new();
    if let Some(items) = parsed.get("models").and_then(Value::as_array) {
        for item in items {
            if let Some(object) = item.as_object() {
                models.push(
                    object
                        .get("name")
                        .cloned()
                        .unwrap_or_else(|| Value::String(String::new())),
                );
            }
        }
    }
    let base = cfg
        .vision_vlm_model
        .split(':')
        .next()
        .unwrap_or("")
        .to_string();
    let present = models
        .iter()
        .any(|model| py_str(model).split(':').next().unwrap_or("") == base);
    (present, models)
}

/// `run_vlm(path, prompt)` — `POST {OLLAMA_URL}/api/generate`.
pub fn run_vlm(cfg: &Config, path: &str, prompt: &str) -> Result<String, ServiceError> {
    let bytes = std::fs::read(path).map_err(|err| ServiceError::Unexpected(err.to_string()))?;
    let encoded = base64::engine::general_purpose::STANDARD.encode(&bytes);
    let client = reqwest::blocking::Client::builder()
        .timeout(Duration::from_secs(cfg.vision_vlm_timeout))
        .build()
        .map_err(|err| ServiceError::Unexpected(err.to_string()))?;
    let url = format!("{}/api/generate", cfg.ollama_url);
    let response = client
        .post(&url)
        .json(&json!({
            "model": cfg.vision_vlm_model,
            "prompt": prompt,
            "images": [encoded],
            "stream": false,
        }))
        .send()
        .map_err(|err| ServiceError::Ocr(format!("VLM request failed: {err}")))?;
    if !response.status().is_success() {
        return Err(ServiceError::Ocr(format!(
            "VLM request failed: HTTP {}",
            response.status()
        )));
    }
    let body = response
        .text()
        .map_err(|err| ServiceError::Ocr(format!("VLM request failed: {err}")))?;
    let data: Value =
        serde_json::from_str(&body).map_err(|err| ServiceError::Unexpected(err.to_string()))?;
    let text = data
        .get("response")
        .cloned()
        .unwrap_or_else(|| Value::String(String::new()));
    if !py_truthy(&text) {
        return Err(ServiceError::Ocr(
            "VLM returned an empty response".to_string(),
        ));
    }
    Ok(py_str(&text))
}

/// `call_service(path, mode)` — orkestrasi backend lokal `oar` / legacy `doctr`.
pub fn call_service(cfg: &Config, path: &str, mode: &str) -> Result<ServiceOutcome, ServiceError> {
    if cfg.ocr_local_backend == "oar" {
        if matches!(mode, "text" | "layout" | "geometry") {
            if ocr_worker::is_available(cfg) {
                match ocr_worker::extract_with_oar(cfg, path, mode) {
                    Ok((data, engine)) => return Ok(ServiceOutcome { data, engine }),
                    Err(WorkerError::Oar(err)) => {
                        if !cfg.doctr_allowed() {
                            return Err(ServiceError::Ocr(format!(
                                "Local OCR worker (oar-ocr) failed: {err}. docTR fallback is disabled (OCR_ALLOW_DOCTR_FALLBACK=false)."
                            )));
                        }
                        tracing::warn!(error = %err, "oar_worker_failed_falling_back_to_doctr");
                    }
                    Err(WorkerError::Unexpected(err)) => {
                        return Err(ServiceError::Unexpected(err));
                    }
                }
            } else if !cfg.doctr_allowed() {
                return Err(ServiceError::Ocr(
                    "Local OCR worker (oar-ocr) is unavailable and docTR fallback is disabled (OCR_ALLOW_DOCTR_FALLBACK=false)."
                        .to_string(),
                ));
            }
        } else if !cfg.doctr_allowed() {
            return Err(ServiceError::Ocr(format!(
                "Mode '{mode}' is not supported by the local oar-ocr worker and docTR fallback is disabled (OCR_ALLOW_DOCTR_FALLBACK=false)."
            )));
        }
    }

    if !cfg.doctr_allowed() {
        return Err(ServiceError::Ocr(
            "Legacy docTR backend is disabled (set OCR_ALLOW_DOCTR_FALLBACK=true to enable)."
                .to_string(),
        ));
    }

    let data = doctr::call_doctr(cfg, path, mode)?;
    Ok(ServiceOutcome {
        data,
        engine: format!("doctr:{}", cfg.doctr_ocr_url),
    })
}

/// `is_oar_worker_available()` untuk `include_geometry` (mode `geometry` vs `layout_with_bbox`).
pub fn is_oar_worker_available(cfg: &Config) -> bool {
    ocr_worker::is_available(cfg)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn layout_to_markdown_matches_python_rules() {
        assert_eq!(layout_to_markdown("  a  \n\n\n\nb\n"), "a\n\nb");
        assert_eq!(layout_to_markdown(""), "");
        assert_eq!(layout_to_markdown("a\r\nb\r\n"), "a\nb");
    }

    #[test]
    fn resolve_input_requires_path_or_base64() {
        let err = resolve_input(None, None).expect_err("harus error");
        assert_eq!(err, "Harus menyertakan image_path atau image_base64");
        let err = resolve_input(Some(&Value::String(String::new())), None).unwrap_err();
        assert_eq!(err, "Harus menyertakan image_path atau image_base64");
    }

    #[test]
    fn decode_base64_matches_python_lenient() {
        assert_eq!(decode_base64_lenient("aGVsbG8=").unwrap(), b"hello");
        assert_eq!(decode_base64_lenient("aGVs bG8").unwrap(), b"hello");
        assert!(decode_base64_lenient("a").is_err());
    }

    #[test]
    fn local_fallback_unsupported_extension_message() {
        assert_eq!(
            local_fallback_text("/tmp/x.PNG"),
            "[Unsupported file type: .png]"
        );
    }
}
