//! Definisi error terstruktur untuk crate `ui-verifier`.

use serde::Serialize;
use thiserror::Error;

/// Error domain untuk verifikasi UI headless.
#[derive(Debug, Error)]
pub enum VerifierError {
    /// URL tidak valid atau melanggar aturan `U1–U5`.
    #[error("URL tidak valid: {0}")]
    InvalidUrl(String),

    /// Target diblokir oleh kebijakan SSRF (`N1–N6`).
    #[error("Akses target diblokir kebijakan keamanan: {0}")]
    SsrfBlocked(String),

    /// Biner Chrome/Chromium tidak ditemukan di sistem.
    #[error("Biner Chrome/Chromium tidak ditemukan (set CHROME_PATH atau pasang chromium)")]
    BrowserNotFound,

    /// Gagal meluncurkan proses browser headless.
    #[error("Gagal meluncurkan browser headless: {0}")]
    LaunchFailed(String),

    /// Gagal memuat halaman target.
    #[error("Gagal navigasi ke halaman target: {0}")]
    NavigationFailed(String),

    /// Operasi melewati batas waktu.
    #[error("Operasi melewati batas waktu ({0} detik)")]
    Timeout(u64),

    /// Gagal mengevaluasi DOM atau mengambil tangkapan layar.
    #[error("Gagal inspeksi DOM/screenshot: {0}")]
    EvaluationFailed(String),

    /// Gagal membaca/menulis berkas lokal.
    #[error("Kesalahan I/O: {0}")]
    Io(#[from] std::io::Error),
}

impl VerifierError {
    /// Kode error stabil untuk konsumen CLI/JSON.
    #[must_use]
    pub fn code(&self) -> &'static str {
        match self {
            Self::InvalidUrl(_) => "INVALID_URL",
            Self::SsrfBlocked(_) => "SSRF_BLOCKED",
            Self::BrowserNotFound => "BROWSER_NOT_FOUND",
            Self::LaunchFailed(_) => "LAUNCH_FAILED",
            Self::NavigationFailed(_) => "NAVIGATION_FAILED",
            Self::Timeout(_) => "TIMEOUT",
            Self::EvaluationFailed(_) => "EVALUATION_FAILED",
            Self::Io(_) => "IO_ERROR",
        }
    }

    /// Menandai apakah kegagalan bersifat sementara.
    #[must_use]
    pub fn retryable(&self) -> bool {
        matches!(self, Self::NavigationFailed(_) | Self::Timeout(_))
    }
}

/// Payload error JSON terstruktur tanpa membocorkan detail internal sensitif.
#[derive(Debug, Serialize)]
pub struct ErrorResponse {
    pub ok: bool,
    pub code: &'static str,
    pub error: String,
    pub retryable: bool,
}

impl From<&VerifierError> for ErrorResponse {
    fn from(err: &VerifierError) -> Self {
        Self {
            ok: false,
            code: err.code(),
            error: err.to_string(),
            retryable: err.retryable(),
        }
    }
}
