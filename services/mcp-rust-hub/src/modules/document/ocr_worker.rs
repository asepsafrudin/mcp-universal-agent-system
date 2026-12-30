//! Klien `oar-worker` — paritas `shared/ocr_worker.py`.
//!
//! - Gambar: subprocess `ocr-worker <image> --model-dir ... --mode ... --threads ... --json`.
//! - PDF: delegasi ke `shared.ocr_worker.extract_with_oar` via `.venv/bin/python`
//!   (render halaman PyMuPDF 200 dpi + worker per halaman) — keputusan GATE 1 E3.

use std::io::Read;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::time::{Duration, Instant};

use serde_json::Value;

use crate::modules::document::config::Config;
use crate::modules::document::pyutil::py_str;
use crate::paths::repo_root;

#[derive(Debug)]
pub enum WorkerError {
    /// Setara `OarWorkerError`.
    Oar(String),
    /// Exception lain (propagasi `TOOL_EXCEPTION` di Python).
    Unexpected(String),
}

struct CommandOutput {
    code: Option<i32>,
    stdout: String,
    stderr: String,
}

fn run_command(mut cmd: Command, timeout_secs: u64) -> Result<CommandOutput, String> {
    cmd.stdout(Stdio::piped()).stderr(Stdio::piped());
    let mut child = cmd
        .spawn()
        .map_err(|err| format!("ocr-worker execution failed: {err}"))?;
    let mut stdout_pipe = child.stdout.take();
    let mut stderr_pipe = child.stderr.take();
    let stdout_thread = std::thread::spawn(move || {
        let mut buf = Vec::new();
        if let Some(pipe) = stdout_pipe.as_mut() {
            let _ = pipe.read_to_end(&mut buf);
        }
        buf
    });
    let stderr_thread = std::thread::spawn(move || {
        let mut buf = Vec::new();
        if let Some(pipe) = stderr_pipe.as_mut() {
            let _ = pipe.read_to_end(&mut buf);
        }
        buf
    });

    let deadline = Instant::now() + Duration::from_secs(timeout_secs);
    let status = loop {
        match child.try_wait() {
            Ok(Some(status)) => break status,
            Ok(None) => {
                if Instant::now() >= deadline {
                    let _ = child.kill();
                    let _ = child.wait();
                    return Err(format!(
                        "ocr-worker execution failed: command timed out after {timeout_secs} seconds"
                    ));
                }
                std::thread::sleep(Duration::from_millis(25));
            }
            Err(err) => return Err(format!("ocr-worker execution failed: {err}")),
        }
    };
    let stdout = stdout_thread.join().unwrap_or_default();
    let stderr = stderr_thread.join().unwrap_or_default();
    Ok(CommandOutput {
        code: status.code(),
        stdout: String::from_utf8_lossy(&stdout).into_owned(),
        stderr: String::from_utf8_lossy(&stderr).into_owned(),
    })
}

/// `resolve_ort_dylib` — `ORT_DYLIB_PATH` atau `libonnxruntime.so*` di venv.
pub fn resolve_ort_dylib() -> Option<PathBuf> {
    if let Some(configured) = std::env::var("ORT_DYLIB_PATH").ok()
        && Path::new(&configured).is_file()
    {
        return Some(PathBuf::from(configured));
    }
    let capi_dir = repo_root()
        .join(".venv")
        .join("lib")
        .join("python3.12")
        .join("site-packages")
        .join("onnxruntime")
        .join("capi");
    if capi_dir.is_dir() {
        let mut candidates: Vec<PathBuf> = std::fs::read_dir(&capi_dir)
            .ok()?
            .flatten()
            .map(|entry| entry.path())
            .filter(|path| {
                path.is_file()
                    && path
                        .file_name()
                        .map(|name| name.to_string_lossy().starts_with("libonnxruntime.so"))
                        .unwrap_or(false)
            })
            .collect();
        candidates.sort();
        if let Some(first) = candidates.into_iter().next() {
            return Some(first);
        }
    }
    None
}

/// `is_oar_worker_available` — binary X_OK + 3 model + ORT dylib.
pub fn is_available(cfg: &Config) -> bool {
    let bin = &cfg.oar_worker_bin;
    let bin_ok = bin.is_file()
        && std::fs::metadata(bin)
            .map(|meta| {
                #[cfg(unix)]
                {
                    use std::os::unix::fs::PermissionsExt;
                    meta.permissions().mode() & 0o111 != 0
                }
                #[cfg(not(unix))]
                {
                    let _ = meta;
                    true
                }
            })
            .unwrap_or(false);
    let model_dir = &cfg.oar_model_dir;
    bin_ok
        && model_dir.join("pp-ocrv5_mobile_det.onnx").is_file()
        && model_dir.join("pp-ocrv5_mobile_rec.onnx").is_file()
        && model_dir.join("ppocrv5_dict.txt").is_file()
        && resolve_ort_dylib().is_some()
}

fn json_response_field(payload: &Value, key: &str, default: &str) -> String {
    match payload.get(key) {
        None => default.to_string(),
        Some(value) => py_str(value),
    }
}

fn run_image(cfg: &Config, image_path: &str, mode: &str) -> Result<Value, WorkerError> {
    let ort_dylib = resolve_ort_dylib().ok_or_else(|| {
        WorkerError::Oar("libonnxruntime.so not found for ocr-worker".to_string())
    })?;
    let worker_mode = if matches!(mode, "text" | "layout" | "geometry") {
        mode
    } else {
        "text"
    };
    let mut cmd = Command::new(&cfg.oar_worker_bin);
    cmd.args([
        image_path,
        "--model-dir",
        &cfg.oar_model_dir.to_string_lossy(),
        "--mode",
        worker_mode,
        "--threads",
        &cfg.oar_threads,
        "--json",
    ]);
    cmd.env("ORT_DYLIB_PATH", &ort_dylib);

    let output = run_command(cmd, cfg.oar_worker_timeout).map_err(WorkerError::Oar)?;
    if output.code != Some(0) {
        let stdout = output.stdout.trim();
        let stderr = output.stderr.trim();
        let detail = if !stdout.is_empty() {
            stdout.to_string()
        } else if !stderr.is_empty() {
            stderr.to_string()
        } else {
            format!("exit {}", output.code.unwrap_or(-1))
        };
        return Err(WorkerError::Oar(format!("ocr-worker error: {detail}")));
    }
    let payload: Value = serde_json::from_str(output.stdout.trim())
        .map_err(|err| WorkerError::Oar(format!("ocr-worker returned invalid JSON: {err}")))?;
    if !payload
        .get("success")
        .map(|v| v.as_bool().unwrap_or(false))
        .unwrap_or(false)
    {
        let message = match payload.get("error") {
            Some(value) => py_str(value),
            None => "ocr-worker failed".to_string(),
        };
        return Err(WorkerError::Oar(message));
    }
    Ok(payload)
}

const PDF_DELEGATE_SCRIPT: &str = r#"
import json, sys
from shared import ocr_worker
try:
    data, engine = ocr_worker.extract_with_oar(sys.argv[1], mode=sys.argv[2])
    payload = {"ok": True, "data": data, "engine": engine}
except Exception as exc:
    payload = {"ok": False, "kind": type(exc).__name__, "error": str(exc)}
print(json.dumps(payload, ensure_ascii=False))
"#;

fn python_executable() -> PathBuf {
    let candidate = repo_root().join(".venv").join("bin").join("python");
    if candidate.is_file() {
        candidate
    } else {
        PathBuf::from("python3")
    }
}

/// Delegasi PDF (render PyMuPDF + `ocr-worker` per halaman) ke
/// `shared.ocr_worker.extract_with_oar` lewat Python subprocess.
fn extract_pdf_via_python(
    cfg: &Config,
    path: &str,
    mode: &str,
) -> Result<(Value, String), WorkerError> {
    let root = repo_root();
    let mut cmd = Command::new(python_executable());
    cmd.args(["-c", PDF_DELEGATE_SCRIPT, path, mode]);
    cmd.current_dir(&root);
    let existing = std::env::var("PYTHONPATH").unwrap_or_default();
    let pythonpath = if existing.is_empty() {
        root.to_string_lossy().into_owned()
    } else {
        format!("{}:{}", root.to_string_lossy(), existing)
    };
    cmd.env("PYTHONPATH", pythonpath);

    let output = run_command(cmd, 3600).map_err(WorkerError::Unexpected)?;
    if output.code != Some(0) {
        return Err(WorkerError::Unexpected(format!(
            "pdf delegate failed: {}",
            output.stderr.trim()
        )));
    }
    let line = output
        .stdout
        .lines()
        .rev()
        .find(|line| line.trim_start().starts_with('{'))
        .ok_or_else(|| {
            WorkerError::Unexpected("pdf delegate returned no JSON payload".to_string())
        })?;
    let payload: Value = serde_json::from_str(line)
        .map_err(|err| WorkerError::Unexpected(format!("pdf delegate invalid JSON: {err}")))?;
    if payload.get("ok").and_then(Value::as_bool) == Some(true) {
        let data = payload.get("data").cloned().unwrap_or(Value::Null);
        let engine = payload
            .get("engine")
            .map(py_str)
            .unwrap_or_else(|| "oar-ocr:pp-ocrv5_mobile".to_string());
        let _ = cfg;
        Ok((data, engine))
    } else {
        let kind = payload
            .get("kind")
            .and_then(Value::as_str)
            .unwrap_or("Exception");
        let error = payload
            .get("error")
            .map(py_str)
            .unwrap_or_else(|| "pdf delegate failed".to_string());
        if kind == "OarWorkerError" {
            Err(WorkerError::Oar(error))
        } else {
            Err(WorkerError::Unexpected(format!("{kind}: {error}")))
        }
    }
}

/// Paritas `extract_with_oar(path, mode)` → `(data, engine_label)`.
pub fn extract_with_oar(
    cfg: &Config,
    path: &str,
    mode: &str,
) -> Result<(Value, String), WorkerError> {
    if !is_available(cfg) {
        return Err(WorkerError::Oar(
            "ocr-worker binary or models are not available".to_string(),
        ));
    }
    let is_pdf = path.to_lowercase().ends_with(".pdf");
    if !is_pdf {
        let payload = run_image(cfg, path, mode)?;
        let engine = json_response_field(&payload, "engine", "oar-ocr:pp-ocrv5_mobile");
        if mode == "geometry" {
            let regions = payload
                .get("regions")
                .cloned()
                .unwrap_or_else(|| Value::Array(Vec::new()));
            return Ok((regions, engine));
        }
        let text = json_response_field(&payload, "text", "");
        return Ok((Value::String(text), engine));
    }
    extract_pdf_via_python(cfg, path, mode)
}
