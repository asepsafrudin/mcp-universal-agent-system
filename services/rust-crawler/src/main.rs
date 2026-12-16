//! Entrypoint biner layanan HTTP sidecar `rust-crawler`.

use rust_crawler::build_app;
use std::net::SocketAddr;
use tokio::net::TcpListener;
use tracing_subscriber::{EnvFilter, fmt};

/// Menunggu sinyal terminasi (`SIGINT` / `SIGTERM`) untuk *graceful shutdown*.
async fn shutdown_signal() {
    let ctrl_c = async {
        if let Err(err) = tokio::signal::ctrl_c().await {
            tracing::error!(error = %err, "Gagal memasang handler Ctrl+C");
        }
    };

    #[cfg(unix)]
    let terminate = async {
        match tokio::signal::unix::signal(tokio::signal::unix::SignalKind::terminate()) {
            Ok(mut sigterm) => {
                sigterm.recv().await;
            }
            Err(err) => {
                tracing::error!(error = %err, "Gagal memasang handler SIGTERM");
            }
        }
    };

    #[cfg(not(unix))]
    let terminate = std::future::pending::<()>();

    tokio::select! {
        _ = ctrl_c => {},
        _ = terminate => {},
    }
    tracing::info!("Sinyal shutdown diterima, menutup server rust-crawler...");
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    let env_filter = EnvFilter::try_from_default_env().unwrap_or_else(|_| EnvFilter::new("info"));
    fmt().json().with_env_filter(env_filter).init();

    let host = std::env::var("RUST_CRAWLER_HOST").unwrap_or_else(|_| "127.0.0.1".to_string());
    let port: u16 = std::env::var("RUST_CRAWLER_PORT")
        .ok()
        .and_then(|v| v.parse().ok())
        .unwrap_or(8110);

    let addr: SocketAddr = format!("{host}:{port}").parse()?;
    let listener = TcpListener::bind(addr).await?;
    let local_addr = listener.local_addr()?;
    tracing::info!(%local_addr, "Layanan rust-crawler siap menerima koneksi");

    axum::serve(listener, build_app())
        .with_graceful_shutdown(shutdown_signal())
        .await?;

    Ok(())
}
