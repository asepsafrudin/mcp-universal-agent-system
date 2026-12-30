//! Backend legacy docTR HTTP (`POST {DOCTR_OCR_URL}/extract`) + chunking PDF
//! besar (`OCR_LARGE_PDF_PAGES`) — paritas `ocr_client.py`. Nonaktif secara
//! default (`OCR_ALLOW_DOCTR_FALLBACK=false`, backend `oar`).

use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::Duration;

use serde_json::Value;

use crate::modules::document::config::Config;
use crate::modules::document::ocr_client::ServiceError;
use crate::modules::document::pyutil::py_repr;
use crate::modules::document::tempfile::unique_temp_path;

fn count_pdf_pages(path: &str) -> usize {
    match lopdf::Document::load(path) {
        Ok(doc) => doc.get_pages().len(),
        Err(err) => {
            tracing::warn!(path = %path, error = %err, "pdf_page_count_failed");
            0
        }
    }
}

fn render_pdf_page(path: &str, page: usize) -> Option<PathBuf> {
    let prefix = unique_temp_path("");
    let prefix_str = prefix.to_string_lossy().into_owned();
    let page_str = page.to_string();
    let status = Command::new("pdftoppm")
        .args([
            "-jpeg",
            "-r",
            "200",
            "-f",
            &page_str,
            "-l",
            &page_str,
            path,
            &prefix_str,
        ])
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status();
    match status {
        Ok(status) if status.success() => {
            let parent = prefix.parent()?.to_path_buf();
            let basename = prefix.file_name()?.to_string_lossy().into_owned();
            let mut matches: Vec<PathBuf> = std::fs::read_dir(&parent)
                .ok()?
                .flatten()
                .map(|entry| entry.path())
                .filter(|candidate| {
                    candidate.is_file()
                        && candidate
                            .file_name()
                            .map(|name| name.to_string_lossy().starts_with(&basename))
                            .unwrap_or(false)
                })
                .collect();
            matches.sort();
            matches.into_iter().next()
        }
        Ok(_) => {
            tracing::warn!(page, "pdf_render_failed");
            None
        }
        Err(err) => {
            tracing::warn!(page, error = %err, "pdf_render_unavailable");
            None
        }
    }
}

fn post_extract(cfg: &Config, path: &str, mode: &str) -> Result<Value, ServiceError> {
    if !Path::new(path).exists() {
        return Err(ServiceError::Ocr(format!("File not found: {path}")));
    }
    let size = std::fs::metadata(path)
        .map_err(|err| ServiceError::Unexpected(err.to_string()))?
        .len();
    let size_mb = size as f64 / (1024.0 * 1024.0);
    if size_mb > cfg.max_file_size_mb as f64 {
        return Err(ServiceError::Ocr(format!(
            "File too large: {:.1}MB exceeds OCR_MAX_FILE_MB={}",
            size_mb, cfg.max_file_size_mb
        )));
    }

    let bytes = std::fs::read(path).map_err(|err| ServiceError::Unexpected(err.to_string()))?;
    let basename = Path::new(path)
        .file_name()
        .map(|name| name.to_string_lossy().into_owned())
        .unwrap_or_default();
    let boundary = format!(
        "----mcpdocument{}",
        unique_temp_path("")
            .to_string_lossy()
            .replace(['/', '-'], "")
    );
    let mut body: Vec<u8> = Vec::with_capacity(bytes.len() + 512);
    body.extend_from_slice(
        format!("--{boundary}\r\nContent-Disposition: form-data; name=\"mode\"\r\n\r\n{mode}\r\n")
            .as_bytes(),
    );
    body.extend_from_slice(
        format!(
            "--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{basename}\"\r\nContent-Type: application/octet-stream\r\n\r\n"
        )
        .as_bytes(),
    );
    body.extend_from_slice(&bytes);
    body.extend_from_slice(format!("\r\n--{boundary}--\r\n").as_bytes());

    let client = reqwest::blocking::Client::builder()
        .timeout(Duration::from_secs(cfg.doctr_ocr_timeout))
        .build()
        .map_err(|err| ServiceError::Unexpected(err.to_string()))?;
    let url = format!("{}/extract", cfg.doctr_ocr_url);
    let response = client
        .post(&url)
        .header(
            reqwest::header::CONTENT_TYPE,
            format!("multipart/form-data; boundary={boundary}"),
        )
        .body(body)
        .send()
        .map_err(|err| ServiceError::Ocr(format!("OCR service request failed: {err}")))?;
    if !response.status().is_success() {
        return Err(ServiceError::Ocr(format!(
            "OCR service request failed: HTTP {}",
            response.status()
        )));
    }
    let text = response
        .text()
        .map_err(|err| ServiceError::Ocr(format!("OCR service request failed: {err}")))?;
    let payload: Value = serde_json::from_str(&text).map_err(|err| {
        ServiceError::Ocr(format!("OCR service returned non-JSON response: {err}"))
    })?;
    if payload.get("status").and_then(Value::as_str) != Some("success") {
        return Err(ServiceError::Ocr(format!(
            "OCR service returned error: {}",
            py_repr(&payload)
        )));
    }
    Ok(payload.get("data").cloned().unwrap_or(Value::Null))
}

pub fn call_doctr(cfg: &Config, path: &str, mode: &str) -> Result<Value, ServiceError> {
    let is_pdf = path.to_lowercase().ends_with(".pdf");
    let num_pages = if is_pdf { count_pdf_pages(path) } else { 0 };

    if is_pdf && num_pages as i64 > cfg.large_pdf_page_threshold {
        tracing::info!(path = %path, pages = num_pages, "large_pdf_chunked");
        let mut combined: Option<Value> = None;
        let mut tmp_paths: Vec<PathBuf> = Vec::new();
        let mut fatal: Option<ServiceError> = None;
        for page in 1..=num_pages {
            let Some(tmp) = render_pdf_page(path, page) else {
                continue;
            };
            tmp_paths.push(tmp.clone());
            let tmp_str = tmp.to_string_lossy().into_owned();
            match post_extract(cfg, &tmp_str, mode) {
                Ok(result) => {
                    combined = match (combined.take(), result) {
                        (None, result) => Some(result),
                        (Some(Value::String(mut acc)), Value::String(text)) => {
                            acc.push_str(&format!("\n\n--- Page Break ({page}) ---\n\n{text}"));
                            Some(Value::String(acc))
                        }
                        (Some(Value::Array(mut acc)), Value::Array(items)) => {
                            acc.extend(items);
                            Some(Value::Array(acc))
                        }
                        (Some(other), _) => Some(other),
                    };
                }
                Err(ServiceError::Ocr(err)) => {
                    tracing::warn!(page, error = %err, "page_failed");
                }
                Err(err) => {
                    fatal = Some(err);
                    break;
                }
            }
        }
        for tmp in tmp_paths {
            let _ = std::fs::remove_file(tmp);
        }
        if let Some(err) = fatal {
            return Err(err);
        }
        return Ok(combined.unwrap_or_else(|| Value::String(String::new())));
    }

    post_extract(cfg, path, mode)
}
