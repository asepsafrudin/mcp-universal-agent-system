//! Konfigurasi modul `document` (env-driven, paritas `ocr_client.py` +
//! `shared/ocr_worker.py`).
//!
//! Berbeda dengan modul Gelombang 1, nilai OCR dibaca hanya dari environment
//! proses (`std::env`) seperti `os.environ` di Python daemon (`mcp_servers.py`
//! meneruskan env proses apa adanya; `config/env/.env.*` tidak dibaca implisit).

use std::path::PathBuf;

use crate::paths::repo_root;

pub const VALID_MODES: [&str; 6] = [
    "fast",
    "standard",
    "deep",
    "structured",
    "vision",
    "handwriting",
];

pub fn env_raw(key: &str) -> Option<String> {
    std::env::var(key).ok()
}

pub fn env_or(key: &str, default: &str) -> String {
    env_raw(key).unwrap_or_else(|| default.to_string())
}

fn env_int(key: &str, default: i64) -> i64 {
    env_or(key, &default.to_string())
        .trim()
        .parse()
        .unwrap_or(default)
}

fn env_flag(key: &str, default: bool) -> bool {
    match env_raw(key) {
        None => default,
        Some(raw) => matches!(
            raw.trim().to_lowercase().as_str(),
            "1" | "true" | "yes" | "on"
        ),
    }
}

#[derive(Debug, Clone)]
pub struct Config {
    pub doctr_ocr_url: String,
    pub doctr_ocr_timeout: u64,
    pub ollama_url: String,
    pub vision_vlm_model: String,
    pub vision_vlm_timeout: u64,
    pub max_file_size_mb: i64,
    pub large_pdf_page_threshold: i64,
    pub ocr_local_backend: String,
    pub doctr_fallback_enabled: bool,
    pub oar_worker_bin: PathBuf,
    pub oar_model_dir: PathBuf,
    pub oar_threads: String,
    pub oar_worker_timeout: u64,
}

impl Config {
    pub fn load() -> Self {
        let root = repo_root();
        let oar_worker_bin = PathBuf::from(env_or(
            "OAR_WORKER_BIN",
            &root
                .join("target")
                .join("release")
                .join("ocr-worker")
                .to_string_lossy(),
        ));
        let oar_model_dir = PathBuf::from(env_or(
            "OAR_OCR_MODEL_DIR",
            &root
                .join("storage")
                .join("models")
                .join("oar-ocr")
                .to_string_lossy(),
        ));
        Self {
            doctr_ocr_url: env_or("DOCTR_OCR_URL", "http://127.0.0.1:8090")
                .trim_end_matches('/')
                .to_string(),
            doctr_ocr_timeout: env_int("DOCTR_OCR_TIMEOUT", 240).max(1) as u64,
            ollama_url: env_or("OLLAMA_URL", "http://localhost:11434")
                .trim_end_matches('/')
                .to_string(),
            vision_vlm_model: env_or("VISION_VLM_MODEL", "minicpm-v:8b"),
            vision_vlm_timeout: env_int("VISION_VLM_TIMEOUT", 120).max(1) as u64,
            max_file_size_mb: env_int("OCR_MAX_FILE_MB", 25),
            large_pdf_page_threshold: env_int("OCR_LARGE_PDF_PAGES", 5),
            ocr_local_backend: env_or("OCR_LOCAL_BACKEND", "oar").trim().to_lowercase(),
            doctr_fallback_enabled: env_flag("OCR_ALLOW_DOCTR_FALLBACK", false),
            oar_worker_bin,
            oar_model_dir,
            oar_threads: env_or("OAR_OCR_THREADS", "4"),
            oar_worker_timeout: env_int("OAR_WORKER_TIMEOUT", 120).max(1) as u64,
        }
    }

    /// `OCR_LOCAL_BACKEND == "doctr"` atau `OCR_ALLOW_DOCTR_FALLBACK=true`.
    pub fn doctr_allowed(&self) -> bool {
        self.ocr_local_backend == "doctr" || self.doctr_fallback_enabled
    }
}

/// `list(VALID_MODES)` Python repr.
pub fn valid_modes_repr() -> &'static str {
    "['fast', 'standard', 'deep', 'structured', 'vision', 'handwriting']"
}
