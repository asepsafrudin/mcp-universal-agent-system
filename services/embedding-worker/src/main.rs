mod cache;
mod engine;
mod error;
mod models;
mod routes;

use std::net::SocketAddr;
use std::sync::Arc;
use std::time::Duration;

use tokio::net::TcpListener;
use tokio::signal;
use tracing::{error, info};
use tracing_subscriber::EnvFilter;

use crate::engine::ModelManager;
use crate::models::{CanonicalEmbedModel, CanonicalRerankModel};
use crate::routes::build_router;

fn env_u64(name: &str, default: u64) -> u64 {
    std::env::var(name)
        .ok()
        .and_then(|v| v.parse::<u64>().ok())
        .unwrap_or(default)
}

fn env_usize(name: &str, default: usize) -> usize {
    std::env::var(name)
        .ok()
        .and_then(|v| v.parse::<usize>().ok())
        .unwrap_or(default)
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let filter = EnvFilter::try_from_default_env().unwrap_or_else(|_| EnvFilter::new("info"));
    tracing_subscriber::fmt()
        .with_env_filter(filter)
        .json()
        .init();

    let host = std::env::var("EMBEDDING_WORKER_HOST").unwrap_or_else(|_| "127.0.0.1".to_string());
    let port = env_u64("EMBEDDING_WORKER_PORT", 8114) as u16;
    let idle_ttl_secs = env_u64("EMBEDDING_IDLE_TTL_SECS", 300);
    let cache_capacity = env_usize("EMBEDDING_CACHE_MAX_ENTRIES", 10_000);

    let default_embed = std::env::var("EMBEDDING_DEFAULT_MODEL")
        .ok()
        .and_then(|v| CanonicalEmbedModel::from_alias(&v))
        .unwrap_or(CanonicalEmbedModel::AllMiniLML6V2);
    let default_rerank = std::env::var("EMBEDDING_DEFAULT_RERANKER")
        .ok()
        .and_then(|v| CanonicalRerankModel::from_alias(&v))
        .unwrap_or(CanonicalRerankModel::JinaRerankerV2BaseMultilingual);

    let manager = Arc::new(ModelManager::new(
        Duration::from_secs(idle_ttl_secs),
        cache_capacity,
        default_embed,
        default_rerank,
    ));

    let reaper_manager = Arc::clone(&manager);
    let reaper_handle = tokio::spawn(async move {
        let mut interval = tokio::time::interval(Duration::from_secs(30));
        loop {
            interval.tick().await;
            let (e, r) = reaper_manager.evict_idle();
            if e > 0 || r > 0 {
                info!(
                    unloaded_embedders = e,
                    unloaded_rerankers = r,
                    "idle_reaper_cycle"
                );
            }
        }
    });

    let addr: SocketAddr = format!("{host}:{port}").parse()?;
    let listener = TcpListener::bind(addr).await?;
    info!(
        listen = %addr,
        idle_ttl_secs = idle_ttl_secs,
        cache_capacity = cache_capacity,
        "embedding-worker siap melayani"
    );

    let app = build_router(Arc::clone(&manager));
    let serve_result = axum::serve(listener, app)
        .with_graceful_shutdown(shutdown_signal())
        .await;

    reaper_handle.abort();

    if let Err(err) = serve_result {
        error!(error = %err, "server berhenti dengan galat");
        return Err(err.into());
    }

    info!("embedding-worker berhenti dengan bersih");
    Ok(())
}

async fn shutdown_signal() {
    let ctrl_c = async {
        if let Err(err) = signal::ctrl_c().await {
            error!(error = %err, "gagal memasang handler ctrl_c");
        }
    };

    #[cfg(unix)]
    let terminate = async {
        match signal::unix::signal(signal::unix::SignalKind::terminate()) {
            Ok(mut sig) => {
                sig.recv().await;
            }
            Err(err) => {
                error!(error = %err, "gagal memasang handler SIGTERM");
            }
        }
    };

    #[cfg(not(unix))]
    let terminate = std::future::pending::<()>();

    tokio::select! {
        _ = ctrl_c => {},
        _ = terminate => {},
    }
}
