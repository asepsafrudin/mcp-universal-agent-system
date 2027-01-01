//! Entrypoint `mcp-rust-hub`: satu binary untuk semua modul Gelombang 1.
//!
//! ```text
//! mcp-rust-hub --module skills --transport stdio
//! mcp-rust-hub --module skills --transport http --port 8006
//! ```
//!
//! Stdout hanya untuk trafik JSON-RPC MCP; seluruh log ke stderr.

use std::net::SocketAddr;

use rmcp::ServiceExt;
use tracing_subscriber::EnvFilter;

use mcp_rust_hub::http;
use mcp_rust_hub::hub::Hub;
use mcp_rust_hub::modules::Module;

const HELP: &str = "\
mcp-rust-hub — hub MCP modular Rust (rmcp + axum), migrasi bertahap PRD 41

USAGE:
    mcp-rust-hub --module <skills> [--transport <stdio|http>] [--host <HOST>] [--port <PORT>] [--read-only]

OPTIONS:
    --module <ID>        Modul domain MCP [required] (bridge, skills, knowledge, memory, orchestrator, fs, document)
    --transport <MODE>   stdio | http [default: http]
    --host <HOST>        Bind host untuk HTTP [default: 127.0.0.1]
    --port <PORT>        Bind port untuk HTTP [default: 8006]
    --read-only          Tolak mutasi (berlaku untuk modul fs)
    -h, --help           Tampilkan bantuan ini
    -V, --version        Tampilkan versi
";

struct Cli {
    module: String,
    transport: String,
    host: String,
    port: u16,
    read_only: bool,
}

impl Cli {
    fn parse(args: impl Iterator<Item = String>) -> Result<Self, String> {
        let mut args = args;
        let mut module = String::new();
        let mut transport = "http".to_string();
        let mut host = "127.0.0.1".to_string();
        let mut port: u16 = 8006;
        let mut read_only = false;

        while let Some(arg) = args.next() {
            match arg.as_str() {
                "--module" => {
                    module = args.next().ok_or("--module membutuhkan nilai")?;
                }
                "--transport" => {
                    transport = args.next().ok_or("--transport membutuhkan nilai")?;
                }
                "--host" => {
                    host = args.next().ok_or("--host membutuhkan nilai")?;
                }
                "--port" => {
                    let raw = args.next().ok_or("--port membutuhkan nilai")?;
                    port = raw
                        .parse()
                        .map_err(|_| format!("nilai --port tidak valid: '{raw}'"))?;
                }
                "--read-only" => {
                    read_only = true;
                }
                "-h" | "--help" => {
                    print!("{HELP}");
                    std::process::exit(0);
                }
                "-V" | "--version" => {
                    println!("mcp-rust-hub {}", env!("CARGO_PKG_VERSION"));
                    std::process::exit(0);
                }
                other => return Err(format!("argumen tidak dikenal: '{other}' (coba --help)")),
            }
        }

        if module.trim().is_empty() {
            return Err("--module wajib diisi".to_string());
        }
        if !matches!(transport.as_str(), "stdio" | "http") {
            return Err(format!(
                "transport tidak dikenal: '{transport}' (pilih stdio atau http)"
            ));
        }
        Ok(Self {
            module,
            transport,
            host,
            port,
            read_only,
        })
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    tracing_subscriber::fmt()
        .json()
        .with_env_filter(
            EnvFilter::try_from_default_env().unwrap_or_else(|_| EnvFilter::new("info")),
        )
        .with_writer(std::io::stderr)
        .init();

    let cli = match Cli::parse(std::env::args().skip(1)) {
        Ok(cli) => cli,
        Err(error) => {
            eprintln!("mcp-rust-hub: {error}");
            std::process::exit(2);
        }
    };

    let module = Module::parse(&cli.module).ok_or_else(|| {
        format!(
            "modul '{}' belum tersedia; modul aktif: bridge, skills, knowledge, memory, orchestrator, fs, document",
            cli.module
        )
    })?;
    if cli.read_only {
        mcp_rust_hub::modules::fs::config::set_read_only(true);
    }
    let hub = Hub::new(module)?;

    match cli.transport.as_str() {
        "stdio" => {
            tracing::info!(module = module.id(), "mcp-rust-hub stdio siap");
            let service = hub.serve(rmcp::transport::stdio()).await?;
            service.waiting().await?;
            Ok(())
        }
        "http" => {
            let addr: SocketAddr = format!("{}:{}", cli.host, cli.port).parse()?;
            let listener = tokio::net::TcpListener::bind(addr).await?;
            if module == Module::Orchestrator {
                let interval_secs =
                    mcp_rust_hub::modules::orchestrator::config::auto_dispatch_interval_secs();
                if interval_secs > 0 {
                    tracing::info!(interval_secs, "autonomous goal_dispatch tick aktif");
                    tokio::spawn(async move {
                        let mut ticker = tokio::time::interval(std::time::Duration::from_secs(
                            interval_secs.max(5),
                        ));
                        // Lewati tick pertama saat boot agar dependensi downstream sempat siap.
                        ticker.tick().await;
                        loop {
                            ticker.tick().await;
                            let res = tokio::task::spawn_blocking(|| {
                                mcp_rust_hub::modules::orchestrator::service::TaskManagerService::new()
                                    .and_then(|svc| svc.run_dispatch_cycle(None))
                            })
                            .await;
                            match res {
                                Ok(Ok(summary)) => {
                                    tracing::debug!(?summary, "autonomous goal_dispatch tick");
                                }
                                Ok(Err(err)) => {
                                    tracing::warn!(%err, "autonomous goal_dispatch gagal");
                                }
                                Err(err) => {
                                    tracing::warn!(%err, "autonomous goal_dispatch join error");
                                }
                            }
                        }
                    });
                }
            }
            tracing::info!(module = module.id(), %addr, "mcp-rust-hub http siap");
            axum::serve(listener, http::router(hub)).await?;
            Ok(())
        }
        other => Err(format!("transport tidak didukung: {other}").into()),
    }
}
