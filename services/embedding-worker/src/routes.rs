use std::sync::Arc;
use std::time::Instant;

use axum::extract::State;
use axum::http::{HeaderName, HeaderValue, Request, StatusCode};
use axum::middleware::{self, Next};
use axum::response::Response;
use axum::routing::{get, post};
use axum::{Json, Router};
use serde::{Deserialize, Serialize};
use tracing::info;
use uuid::Uuid;

use crate::cache::CacheStats;
use crate::engine::ModelManager;
use crate::error::AppError;
use crate::models::{CanonicalEmbedModel, CanonicalRerankModel, ModelDescriptor};

const REQUEST_ID_HEADER: &str = "x-request-id";
const MAX_BATCH_TEXTS: usize = 256;

#[derive(Debug, Serialize)]
pub struct HealthResponse {
    pub status: &'static str,
    pub service: &'static str,
    pub idle_ttl_secs: u64,
    pub loaded_embedders: Vec<&'static str>,
    pub loaded_rerankers: Vec<&'static str>,
    pub cache: CacheStats,
}

#[derive(Debug, Serialize)]
pub struct ReadyResponse {
    pub status: &'static str,
}

#[derive(Debug, Serialize)]
pub struct ModelsResponse {
    pub models: Vec<ModelDescriptor>,
}

#[derive(Debug, Deserialize)]
#[serde(untagged)]
pub enum TextInput {
    Single(String),
    Batch(Vec<String>),
}

impl TextInput {
    fn into_vec(self) -> Vec<String> {
        match self {
            Self::Single(s) => vec![s],
            Self::Batch(v) => v,
        }
    }
}

#[derive(Debug, Deserialize)]
pub struct OllamaEmbedRequest {
    pub model: Option<String>,
    pub input: TextInput,
}

#[derive(Debug, Serialize)]
pub struct OllamaEmbedResponse {
    pub model: &'static str,
    pub embeddings: Vec<Vec<f32>>,
}

#[derive(Debug, Deserialize)]
pub struct OpenAiEmbedRequest {
    pub model: Option<String>,
    pub input: TextInput,
}

#[derive(Debug, Serialize)]
pub struct OpenAiEmbedItem {
    pub object: &'static str,
    pub index: usize,
    pub embedding: Vec<f32>,
}

#[derive(Debug, Serialize)]
pub struct OpenAiUsage {
    pub prompt_tokens: usize,
    pub total_tokens: usize,
}

#[derive(Debug, Serialize)]
pub struct OpenAiEmbedResponse {
    pub object: &'static str,
    pub data: Vec<OpenAiEmbedItem>,
    pub model: &'static str,
    pub usage: OpenAiUsage,
}

#[derive(Debug, Deserialize)]
pub struct RerankRequest {
    pub model: Option<String>,
    pub query: String,
    pub documents: Vec<String>,
    pub top_n: Option<usize>,
    pub return_documents: Option<bool>,
}

#[derive(Debug, Serialize)]
pub struct RerankResultBody {
    pub index: usize,
    pub relevance_score: f32,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub document: Option<String>,
}

#[derive(Debug, Serialize)]
pub struct RerankResponse {
    pub model: &'static str,
    pub results: Vec<RerankResultBody>,
}

pub fn build_router(manager: Arc<ModelManager>) -> Router {
    Router::new()
        .route("/health", get(health))
        .route("/ready", get(ready))
        .route("/v1/models", get(list_models))
        .route("/api/embed", post(ollama_embed))
        .route("/v1/embeddings", post(openai_embeddings))
        .route("/v1/rerank", post(rerank))
        .layer(middleware::from_fn(request_id_and_log))
        .with_state(manager)
}

async fn request_id_and_log(mut req: Request<axum::body::Body>, next: Next) -> Response {
    let start = Instant::now();
    let request_id = req
        .headers()
        .get(REQUEST_ID_HEADER)
        .and_then(|v| v.to_str().ok())
        .filter(|s| !s.is_empty())
        .map(ToOwned::to_owned)
        .unwrap_or_else(|| Uuid::new_v4().to_string());

    let method = req.method().clone();
    let path = req.uri().path().to_string();

    if let Ok(header_val) = HeaderValue::from_str(&request_id) {
        req.headers_mut()
            .insert(HeaderName::from_static(REQUEST_ID_HEADER), header_val);
    }

    let mut response = next.run(req).await;
    if let Ok(header_val) = HeaderValue::from_str(&request_id) {
        response
            .headers_mut()
            .insert(HeaderName::from_static(REQUEST_ID_HEADER), header_val);
    }

    let status = response.status().as_u16();
    let duration_ms = start.elapsed().as_secs_f64() * 1000.0;
    info!(
        request_id = %request_id,
        method = %method,
        path = %path,
        status = status,
        duration_ms = duration_ms,
        "http_request"
    );

    response
}

async fn health(State(manager): State<Arc<ModelManager>>) -> Json<HealthResponse> {
    Json(HealthResponse {
        status: "ok",
        service: "embedding-worker",
        idle_ttl_secs: manager.idle_ttl_secs(),
        loaded_embedders: manager.loaded_embed_models(),
        loaded_rerankers: manager.loaded_rerank_models(),
        cache: manager.cache_stats(),
    })
}

async fn ready() -> (StatusCode, Json<ReadyResponse>) {
    (StatusCode::OK, Json(ReadyResponse { status: "ready" }))
}

async fn list_models(State(manager): State<Arc<ModelManager>>) -> Json<ModelsResponse> {
    let loaded_embed = manager.loaded_embed_models();
    let loaded_rerank = manager.loaded_rerank_models();

    let mut models = Vec::new();
    for m in CanonicalEmbedModel::all() {
        let name = m.canonical_name();
        models.push(ModelDescriptor {
            id: name,
            kind: "embedding",
            dimension: Some(m.dimension()),
            loaded: loaded_embed.contains(&name),
        });
    }
    for m in CanonicalRerankModel::all() {
        let name = m.canonical_name();
        models.push(ModelDescriptor {
            id: name,
            kind: "reranker",
            dimension: None,
            loaded: loaded_rerank.contains(&name),
        });
    }

    Json(ModelsResponse { models })
}

fn resolve_embed_model(
    manager: &ModelManager,
    requested: Option<&str>,
) -> Result<CanonicalEmbedModel, AppError> {
    match requested {
        None => Ok(manager.default_embed_model()),
        Some(raw) if raw.trim().is_empty() => Ok(manager.default_embed_model()),
        Some(raw) => CanonicalEmbedModel::from_alias(raw)
            .ok_or_else(|| AppError::UnknownModel(raw.to_string())),
    }
}

fn validate_texts(texts: &[String]) -> Result<(), AppError> {
    if texts.is_empty() {
        return Err(AppError::BadRequest(
            "Daftar input tidak boleh kosong".to_string(),
        ));
    }
    if texts.len() > MAX_BATCH_TEXTS {
        return Err(AppError::BadRequest(format!(
            "Ukuran batch melebihi batas maksimum ({MAX_BATCH_TEXTS})"
        )));
    }
    Ok(())
}

async fn ollama_embed(
    State(manager): State<Arc<ModelManager>>,
    Json(req): Json<OllamaEmbedRequest>,
) -> Result<Json<OllamaEmbedResponse>, AppError> {
    let model = resolve_embed_model(&manager, req.model.as_deref())?;
    let texts = req.input.into_vec();
    validate_texts(&texts)?;

    let embeddings = manager.embed(model, texts).await?;
    Ok(Json(OllamaEmbedResponse {
        model: model.canonical_name(),
        embeddings,
    }))
}

async fn openai_embeddings(
    State(manager): State<Arc<ModelManager>>,
    Json(req): Json<OpenAiEmbedRequest>,
) -> Result<Json<OpenAiEmbedResponse>, AppError> {
    let model = resolve_embed_model(&manager, req.model.as_deref())?;
    let texts = req.input.into_vec();
    validate_texts(&texts)?;

    let approx_tokens: usize = texts
        .iter()
        .map(|t| t.split_whitespace().count().max(1))
        .sum();
    let embeddings = manager.embed(model, texts).await?;
    let data = embeddings
        .into_iter()
        .enumerate()
        .map(|(index, embedding)| OpenAiEmbedItem {
            object: "embedding",
            index,
            embedding,
        })
        .collect();

    Ok(Json(OpenAiEmbedResponse {
        object: "list",
        data,
        model: model.canonical_name(),
        usage: OpenAiUsage {
            prompt_tokens: approx_tokens,
            total_tokens: approx_tokens,
        },
    }))
}

async fn rerank(
    State(manager): State<Arc<ModelManager>>,
    Json(req): Json<RerankRequest>,
) -> Result<Json<RerankResponse>, AppError> {
    if req.query.trim().is_empty() {
        return Err(AppError::BadRequest(
            "Field query tidak boleh kosong".to_string(),
        ));
    }
    validate_texts(&req.documents)?;

    let model = match req.model.as_deref() {
        None => manager.default_rerank_model(),
        Some(raw) if raw.trim().is_empty() => manager.default_rerank_model(),
        Some(raw) => CanonicalRerankModel::from_alias(raw)
            .ok_or_else(|| AppError::UnknownModel(raw.to_string()))?,
    };

    let return_docs = req.return_documents.unwrap_or(false);
    let ranked = manager
        .rerank(model, req.query, req.documents, req.top_n, return_docs)
        .await?;

    let results = ranked
        .into_iter()
        .map(|item| RerankResultBody {
            index: item.index,
            relevance_score: item.relevance_score,
            document: item.document,
        })
        .collect();

    Ok(Json(RerankResponse {
        model: model.canonical_name(),
        results,
    }))
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;
    use std::time::Duration;

    use axum::body::Body;
    use axum::http::{Request, StatusCode};
    use http_body_util::BodyExt;
    use serde_json::Value;
    use tower::ServiceExt;

    use super::build_router;
    use crate::engine::ModelManager;
    use crate::models::{CanonicalEmbedModel, CanonicalRerankModel};

    fn test_app() -> axum::Router {
        let manager = Arc::new(ModelManager::new(
            Duration::from_secs(300),
            128,
            CanonicalEmbedModel::AllMiniLML6V2,
            CanonicalRerankModel::JinaRerankerV2BaseMultilingual,
        ));
        build_router(manager)
    }

    #[tokio::test]
    async fn health_and_ready_endpoints_return_ok() {
        let app = test_app();

        let health_res = app
            .clone()
            .oneshot(
                Request::builder()
                    .uri("/health")
                    .body(Body::empty())
                    .unwrap(),
            )
            .await
            .unwrap();
        assert_eq!(health_res.status(), StatusCode::OK);
        assert!(health_res.headers().contains_key("x-request-id"));

        let body = health_res.into_body().collect().await.unwrap().to_bytes();
        let json: Value = serde_json::from_slice(&body).unwrap();
        assert_eq!(json["status"], "ok");
        assert_eq!(json["service"], "embedding-worker");

        let ready_res = app
            .oneshot(
                Request::builder()
                    .uri("/ready")
                    .body(Body::empty())
                    .unwrap(),
            )
            .await
            .unwrap();
        assert_eq!(ready_res.status(), StatusCode::OK);
    }

    #[tokio::test]
    async fn models_endpoint_lists_supported_models() {
        let app = test_app();
        let res = app
            .oneshot(
                Request::builder()
                    .uri("/v1/models")
                    .body(Body::empty())
                    .unwrap(),
            )
            .await
            .unwrap();
        assert_eq!(res.status(), StatusCode::OK);
        let body = res.into_body().collect().await.unwrap().to_bytes();
        let json: Value = serde_json::from_slice(&body).unwrap();
        let models = json["models"].as_array().unwrap();
        assert!(models.iter().any(|m| m["id"] == "all-minilm"));
        assert!(models.iter().any(|m| m["id"] == "nomic-embed-text-q"));
        assert!(
            models
                .iter()
                .any(|m| m["id"] == "jina-reranker-v2-base-multilingual")
        );
    }

    #[tokio::test]
    async fn unknown_model_returns_bad_request() {
        let app = test_app();
        let req = Request::builder()
            .method("POST")
            .uri("/api/embed")
            .header("content-type", "application/json")
            .body(Body::from(r#"{"model":"nonexistent","input":"halo"}"#))
            .unwrap();
        let res = app.oneshot(req).await.unwrap();
        assert_eq!(res.status(), StatusCode::BAD_REQUEST);
        let body = res.into_body().collect().await.unwrap().to_bytes();
        let json: Value = serde_json::from_slice(&body).unwrap();
        assert_eq!(json["code"], "UNKNOWN_MODEL");
    }
}
