use axum::Json;
use axum::http::StatusCode;
use axum::response::{IntoResponse, Response};
use serde::Serialize;
use thiserror::Error;

#[derive(Debug, Error)]
pub enum AppError {
    #[error("Permintaan tidak valid: {0}")]
    BadRequest(String),

    #[error("Model tidak dikenal: {0}")]
    UnknownModel(String),

    #[error("Gagal memuat atau menjalankan model inferensi")]
    InferenceFailed,

    #[error("Kesalahan internal layanan")]
    Internal,
}

#[derive(Debug, Serialize)]
pub struct ErrorBody {
    pub code: &'static str,
    pub error: String,
    pub retryable: bool,
}

impl IntoResponse for AppError {
    fn into_response(self) -> Response {
        let (status, code, retryable, message) = match &self {
            AppError::BadRequest(msg) => (
                StatusCode::BAD_REQUEST,
                "INVALID_REQUEST",
                false,
                msg.clone(),
            ),
            AppError::UnknownModel(name) => (
                StatusCode::BAD_REQUEST,
                "UNKNOWN_MODEL",
                false,
                format!("Model tidak didukung: {name}"),
            ),
            AppError::InferenceFailed => (
                StatusCode::SERVICE_UNAVAILABLE,
                "INFERENCE_FAILED",
                true,
                "Gagal memproses inferensi model".to_string(),
            ),
            AppError::Internal => (
                StatusCode::INTERNAL_SERVER_ERROR,
                "INTERNAL_ERROR",
                false,
                "Terjadi kesalahan internal".to_string(),
            ),
        };

        (
            status,
            Json(ErrorBody {
                code,
                error: message,
                retryable,
            }),
        )
            .into_response()
    }
}
