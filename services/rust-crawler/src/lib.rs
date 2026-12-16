//! Pustaka inti layanan HTTP sidecar `rust-crawler` untuk ekosistem MCP Unified Hub.

pub mod browser_bridge;
pub mod scraper_engine;
pub mod ssrf;
pub mod state_machine;
pub mod taxonomy;

use axum::{
    Json, Router,
    extract::{DefaultBodyLimit, State},
    http::{HeaderMap, StatusCode},
    routing::{get, post},
};
use scraper_engine::{
    MAX_CONCURRENT_SCRAPES, MapRequest, MapResponse, ScrapeError, ScrapeRequest, ScrapeResponse,
    build_concurrency_semaphore, map_domain_urls, scrape_url,
};
use serde::Serialize;
use ssrf::safe_host_for_log;
use std::sync::Arc;
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Instant;
use tokio::sync::Semaphore;

static REQUEST_COUNTER: AtomicU64 = AtomicU64::new(1);

/// Penghitung metrik operasional in-memory (`L3`).
#[derive(Default)]
pub struct MetricsCounters {
    pub requests_total: AtomicU64,
    pub requests_ok: AtomicU64,
    pub ssrf_blocked_total: AtomicU64,
    pub unauthorized_total: AtomicU64,
    pub truncated_total: AtomicU64,
    pub total_latency_ms: AtomicU64,
}

/// State bersama router Axum.
#[derive(Clone)]
pub struct AppState {
    pub semaphore: Arc<Semaphore>,
    pub internal_token: Option<String>,
    pub metrics: Arc<MetricsCounters>,
}

/// Payload respons untuk endpoint `/health` dan `/ready`.
#[derive(Debug, Serialize)]
struct HealthResponse {
    status: &'static str,
    service: &'static str,
    version: &'static str,
}

/// Payload respons untuk endpoint `GET /metrics` (`L3`).
#[derive(Debug, Serialize)]
struct MetricsResponse {
    service: &'static str,
    version: &'static str,
    requests_total: u64,
    requests_ok: u64,
    ssrf_blocked_total: u64,
    unauthorized_total: u64,
    truncated_total: u64,
    avg_latency_ms: u64,
    max_concurrency: usize,
    available_permits: usize,
}

/// Payload error terstruktur untuk seluruh endpoint HTTP (`K1–K4`).
#[derive(Debug, Serialize)]
struct ErrorResponse {
    code: &'static str,
    error: String,
    retryable: bool,
    request_id: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    access_diagnostics: Option<Box<taxonomy::AccessDiagnostics>>,
}

/// Pembandingan token *constant-time* untuk mencegah *timing attack* (`N7`).
fn constant_time_eq(a: &[u8], b: &[u8]) -> bool {
    if a.len() != b.len() {
        return false;
    }
    let mut diff = 0u8;
    for (&x, &y) in a.iter().zip(b.iter()) {
        diff |= x ^ y;
    }
    diff == 0
}

/// Memverifikasi header `X-Internal-Token` apabila `internal_token` diaktifkan (`N7`).
fn verify_internal_token(headers: &HeaderMap, expected: Option<&str>) -> bool {
    let Some(expected_token) = expected else {
        return true;
    };
    let provided = headers
        .get("x-internal-token")
        .and_then(|v| v.to_str().ok())
        .map(str::trim)
        .unwrap_or("");
    constant_time_eq(provided.as_bytes(), expected_token.as_bytes())
}

/// Mengambil `X-Request-Id` dari header atau menghasilkan ID unik lokal (`L1`).
fn resolve_request_id(headers: &HeaderMap) -> String {
    headers
        .get("x-request-id")
        .and_then(|v| v.to_str().ok())
        .map(str::trim)
        .filter(|s| !s.is_empty() && s.len() <= 128)
        .map(str::to_string)
        .unwrap_or_else(|| {
            let seq = REQUEST_COUNTER.fetch_add(1, Ordering::Relaxed);
            format!("rc-{seq}")
        })
}

/// Handler `GET /health` (liveness) untuk verifikasi proses hidup (`O2`).
async fn health_handler() -> (StatusCode, Json<HealthResponse>) {
    (
        StatusCode::OK,
        Json(HealthResponse {
            status: "ok",
            service: "rust-crawler",
            version: env!("CARGO_PKG_VERSION"),
        }),
    )
}

/// Handler `GET /ready` (readiness) untuk memverifikasi kapasitas layanan (`O2`).
async fn ready_handler(State(state): State<AppState>) -> (StatusCode, Json<HealthResponse>) {
    if state.semaphore.available_permits() > 0 {
        (
            StatusCode::OK,
            Json(HealthResponse {
                status: "ready",
                service: "rust-crawler",
                version: env!("CARGO_PKG_VERSION"),
            }),
        )
    } else {
        (
            StatusCode::SERVICE_UNAVAILABLE,
            Json(HealthResponse {
                status: "busy",
                service: "rust-crawler",
                version: env!("CARGO_PKG_VERSION"),
            }),
        )
    }
}

/// Handler `GET /metrics` untuk observabilitas operasional (`L3`).
async fn metrics_handler(State(state): State<AppState>) -> (StatusCode, Json<MetricsResponse>) {
    let total = state.metrics.requests_total.load(Ordering::Relaxed);
    let total_ms = state.metrics.total_latency_ms.load(Ordering::Relaxed);
    let avg_latency_ms = total_ms.checked_div(total).unwrap_or(0);

    (
        StatusCode::OK,
        Json(MetricsResponse {
            service: "rust-crawler",
            version: env!("CARGO_PKG_VERSION"),
            requests_total: total,
            requests_ok: state.metrics.requests_ok.load(Ordering::Relaxed),
            ssrf_blocked_total: state.metrics.ssrf_blocked_total.load(Ordering::Relaxed),
            unauthorized_total: state.metrics.unauthorized_total.load(Ordering::Relaxed),
            truncated_total: state.metrics.truncated_total.load(Ordering::Relaxed),
            avg_latency_ms,
            max_concurrency: MAX_CONCURRENT_SCRAPES,
            available_permits: state.semaphore.available_permits(),
        }),
    )
}

/// Memetakan `ScrapeError` ke HTTP status code dan payload aman tanpa detail internal (`K2–K4`).
fn map_scrape_error(err: &ScrapeError, request_id: String) -> (StatusCode, Json<ErrorResponse>) {
    let code = err.code();
    let status = match code {
        "INVALID_URL" => StatusCode::BAD_REQUEST,
        "SSRF_BLOCKED" => StatusCode::FORBIDDEN,
        "UNSUPPORTED_MEDIA_TYPE" => StatusCode::UNSUPPORTED_MEDIA_TYPE,
        "PAYLOAD_TOO_LARGE" => StatusCode::PAYLOAD_TOO_LARGE,
        "RATE_LIMITED" => StatusCode::TOO_MANY_REQUESTS,
        "BLOCKED_BY_SITE" => StatusCode::UNPROCESSABLE_ENTITY,
        "TIMEOUT" => StatusCode::GATEWAY_TIMEOUT,
        _ => StatusCode::BAD_GATEWAY,
    };

    let access_diagnostics = match err {
        ScrapeError::BlockedBySite(diag) => Some(diag.clone()),
        _ => None,
    };

    (
        status,
        Json(ErrorResponse {
            code,
            error: err.to_string(),
            retryable: err.retryable(),
            request_id,
            access_diagnostics,
        }),
    )
}

/// Handler `POST /v1/scrape` untuk mengambil URL tunggal menjadi Markdown (`N7`, `L1–L3`).
async fn scrape_handler(
    State(state): State<AppState>,
    headers: HeaderMap,
    Json(payload): Json<ScrapeRequest>,
) -> Result<(StatusCode, Json<ScrapeResponse>), (StatusCode, Json<ErrorResponse>)> {
    let started = Instant::now();
    let request_id = resolve_request_id(&headers);
    state.metrics.requests_total.fetch_add(1, Ordering::Relaxed);

    if !verify_internal_token(&headers, state.internal_token.as_deref()) {
        state
            .metrics
            .unauthorized_total
            .fetch_add(1, Ordering::Relaxed);
        tracing::warn!(request_id = %request_id, "Akses /v1/scrape ditolak: token internal tidak valid");
        return Err((
            StatusCode::UNAUTHORIZED,
            Json(ErrorResponse {
                code: "UNAUTHORIZED",
                error: "Token internal tidak valid atau tidak disertakan".to_string(),
                retryable: false,
                request_id,
                access_diagnostics: None,
            }),
        ));
    }

    let safe_host = safe_host_for_log(&payload.url);

    let outcome = scrape_url(&payload, &request_id, &state.semaphore).await;
    let elapsed_ms = u64::try_from(started.elapsed().as_millis()).unwrap_or(u64::MAX);
    state
        .metrics
        .total_latency_ms
        .fetch_add(elapsed_ms, Ordering::Relaxed);

    match outcome {
        Ok(res) => {
            state.metrics.requests_ok.fetch_add(1, Ordering::Relaxed);
            if res.truncated {
                state
                    .metrics
                    .truncated_total
                    .fetch_add(1, Ordering::Relaxed);
            }
            tracing::info!(
                request_id = %request_id,
                host = %safe_host,
                status_code = res.status_code,
                truncated = res.truncated,
                elapsed_ms = elapsed_ms,
                "Scrape berhasil"
            );
            Ok((StatusCode::OK, Json(res)))
        }
        Err(err) => {
            if err.code() == "SSRF_BLOCKED" {
                state
                    .metrics
                    .ssrf_blocked_total
                    .fetch_add(1, Ordering::Relaxed);
            }
            // Kontrol L2 & L4: log hanya host (tanpa query string) dan detail internal untuk audit.
            tracing::warn!(
                request_id = %request_id,
                host = %safe_host,
                code = err.code(),
                elapsed_ms = elapsed_ms,
                detail = %err.internal_detail(),
                "Permintaan scrape ditolak atau gagal"
            );
            Err(map_scrape_error(&err, request_id))
        }
    }
}

/// Handler `POST /v1/map` untuk memetakan URL internal satu domain (`N7`, `L1–L3`).
async fn map_handler(
    State(state): State<AppState>,
    headers: HeaderMap,
    Json(payload): Json<MapRequest>,
) -> Result<(StatusCode, Json<MapResponse>), (StatusCode, Json<ErrorResponse>)> {
    let started = Instant::now();
    let request_id = resolve_request_id(&headers);
    state.metrics.requests_total.fetch_add(1, Ordering::Relaxed);

    if !verify_internal_token(&headers, state.internal_token.as_deref()) {
        state
            .metrics
            .unauthorized_total
            .fetch_add(1, Ordering::Relaxed);
        tracing::warn!(request_id = %request_id, "Akses /v1/map ditolak: token internal tidak valid");
        return Err((
            StatusCode::UNAUTHORIZED,
            Json(ErrorResponse {
                code: "UNAUTHORIZED",
                error: "Token internal tidak valid atau tidak disertakan".to_string(),
                retryable: false,
                request_id,
                access_diagnostics: None,
            }),
        ));
    }

    let safe_host = safe_host_for_log(&payload.url);
    let outcome = map_domain_urls(&payload, &request_id, &state.semaphore).await;
    let elapsed_ms = u64::try_from(started.elapsed().as_millis()).unwrap_or(u64::MAX);
    state
        .metrics
        .total_latency_ms
        .fetch_add(elapsed_ms, Ordering::Relaxed);

    match outcome {
        Ok(res) => {
            state.metrics.requests_ok.fetch_add(1, Ordering::Relaxed);
            tracing::info!(
                request_id = %request_id,
                host = %safe_host,
                total = res.total,
                elapsed_ms = elapsed_ms,
                "Map domain berhasil"
            );
            Ok((StatusCode::OK, Json(res)))
        }
        Err(err) => {
            if err.code() == "SSRF_BLOCKED" {
                state
                    .metrics
                    .ssrf_blocked_total
                    .fetch_add(1, Ordering::Relaxed);
            }
            tracing::warn!(
                request_id = %request_id,
                host = %safe_host,
                code = err.code(),
                elapsed_ms = elapsed_ms,
                detail = %err.internal_detail(),
                "Permintaan map ditolak atau gagal"
            );
            Err(map_scrape_error(&err, request_id))
        }
    }
}

/// Membangun router Axum utama dengan pembacaan `RUST_CRAWLER_INTERNAL_TOKEN` dari environment.
pub fn build_app() -> Router {
    let internal_token = std::env::var("RUST_CRAWLER_INTERNAL_TOKEN")
        .ok()
        .map(|s| s.trim().to_string())
        .filter(|s| !s.is_empty());
    build_app_with_token(internal_token)
}

/// Membangun router Axum dengan konfigurasi token internal eksplisit (`N7`).
pub fn build_app_with_token(internal_token: Option<String>) -> Router {
    let bridge_state = Arc::new(browser_bridge::BridgeState::disabled(
        internal_token.clone(),
    ));
    build_app_with_bridge(internal_token, bridge_state)
}

/// Membangun router Axum lengkap dengan state Browser Bridge & batas upload 50 MB.
pub fn build_app_with_bridge(
    internal_token: Option<String>,
    bridge_state: Arc<browser_bridge::BridgeState>,
) -> Router {
    let state = AppState {
        semaphore: build_concurrency_semaphore(),
        internal_token,
        metrics: Arc::new(MetricsCounters::default()),
    };

    let bridge_router = Router::new()
        .route(
            "/v1/browser-bridge/lease",
            post(browser_bridge::handle_lease),
        )
        .route(
            "/v1/browser-bridge/ingest",
            post(browser_bridge::handle_ingest),
        )
        .route("/v1/browser-bridge/fail", post(browser_bridge::handle_fail))
        .layer(DefaultBodyLimit::max(50 * 1024 * 1024))
        .with_state(bridge_state);

    Router::new()
        .route("/health", get(health_handler))
        .route("/ready", get(ready_handler))
        .route("/metrics", get(metrics_handler))
        .route("/v1/scrape", post(scrape_handler))
        .route("/v1/map", post(map_handler))
        .with_state(state)
        .merge(bridge_router)
}

#[cfg(test)]
mod tests {
    use super::*;
    use axum::{body::Body, http::Request};
    use http_body_util::BodyExt;
    use tower::ServiceExt;

    #[tokio::test]
    async fn health_ready_and_metrics_endpoints_return_ok_json() {
        let app = build_app_with_token(Some("secret-token".to_string()));
        for path in ["/health", "/ready", "/metrics"] {
            let req = Request::builder()
                .uri(path)
                .body(Body::empty())
                .expect("request valid");

            let resp = app.clone().oneshot(req).await.expect("oneshot berhasil");
            assert_eq!(resp.status(), StatusCode::OK);
        }
    }

    #[tokio::test]
    async fn scrape_endpoint_requires_valid_internal_token_when_configured() {
        let app = build_app_with_token(Some("token-rahasia-123".to_string()));

        // 1. Tanpa token -> 401 UNAUTHORIZED
        let req_no_token = Request::builder()
            .method("POST")
            .uri("/v1/scrape")
            .header("content-type", "application/json")
            .header("x-request-id", "auth-test-1")
            .body(Body::from(r#"{"url":"https://example.com"}"#))
            .expect("request valid");
        let resp_no_token = app.clone().oneshot(req_no_token).await.expect("oneshot ok");
        assert_eq!(resp_no_token.status(), StatusCode::UNAUTHORIZED);

        // 2. Token salah -> 401 UNAUTHORIZED
        let req_bad_token = Request::builder()
            .method("POST")
            .uri("/v1/scrape")
            .header("content-type", "application/json")
            .header("x-internal-token", "salah")
            .body(Body::from(r#"{"url":"https://example.com"}"#))
            .expect("request valid");
        let resp_bad_token = app
            .clone()
            .oneshot(req_bad_token)
            .await
            .expect("oneshot ok");
        assert_eq!(resp_bad_token.status(), StatusCode::UNAUTHORIZED);

        // 3. Token valid -> melewati auth (kemudian diblokir SSRF pada 127.0.0.1 -> 403)
        let req_ok_token = Request::builder()
            .method("POST")
            .uri("/v1/scrape")
            .header("content-type", "application/json")
            .header("x-internal-token", "token-rahasia-123")
            .body(Body::from(r#"{"url":"http://127.0.0.1/health"}"#))
            .expect("request valid");
        let resp_ok_token = app.clone().oneshot(req_ok_token).await.expect("oneshot ok");
        assert_eq!(resp_ok_token.status(), StatusCode::FORBIDDEN);

        // 4. Verifikasi metrik tercatat pada /metrics
        let metrics_req = Request::builder()
            .uri("/metrics")
            .body(Body::empty())
            .expect("request valid");
        let metrics_resp = app.oneshot(metrics_req).await.expect("oneshot ok");
        let body_bytes = metrics_resp
            .into_body()
            .collect()
            .await
            .expect("body terbaca")
            .to_bytes();
        let metrics_json: serde_json::Value =
            serde_json::from_slice(&body_bytes).expect("JSON metrik valid");
        assert_eq!(metrics_json["requests_total"], 3);
        assert_eq!(metrics_json["unauthorized_total"], 2);
        assert_eq!(metrics_json["ssrf_blocked_total"], 1);
    }

    #[tokio::test]
    async fn scrape_endpoint_blocks_ssrf_without_leaking_ip_and_preserves_request_id() {
        let app = build_app_with_token(None);
        let req = Request::builder()
            .method("POST")
            .uri("/v1/scrape")
            .header("content-type", "application/json")
            .header("x-request-id", "wa-trace-99")
            .body(Body::from(r#"{"url":"http://127.0.0.1/health"}"#))
            .expect("request valid");

        let resp = app.oneshot(req).await.expect("oneshot berhasil");
        assert_eq!(resp.status(), StatusCode::FORBIDDEN);

        let body_bytes = resp
            .into_body()
            .collect()
            .await
            .expect("body terbaca")
            .to_bytes();
        let json: serde_json::Value =
            serde_json::from_slice(&body_bytes).expect("JSON valid dari /v1/scrape");
        assert_eq!(json["code"], "SSRF_BLOCKED");
        assert_eq!(json["retryable"], false);
        assert_eq!(json["request_id"], "wa-trace-99");
        assert!(!json["error"].as_str().unwrap_or("").contains("127.0.0.1"));

        let app2 = build_app_with_token(None);
        let req2 = Request::builder()
            .method("POST")
            .uri("/v1/scrape")
            .header("content-type", "application/json")
            .body(Body::from(r#"{"url":"bukan-url"}"#))
            .expect("request valid");

        let resp2 = app2.oneshot(req2).await.expect("oneshot berhasil");
        assert_eq!(resp2.status(), StatusCode::BAD_REQUEST);

        let app3 = build_app_with_token(None);
        let req3 = Request::builder()
            .method("POST")
            .uri("/v1/map")
            .header("content-type", "application/json")
            .body(Body::from(r#"{"url":"http://169.254.169.254/"}"#))
            .expect("request valid");
        let resp3 = app3.oneshot(req3).await.expect("oneshot berhasil");
        assert_eq!(resp3.status(), StatusCode::FORBIDDEN);
    }
}
