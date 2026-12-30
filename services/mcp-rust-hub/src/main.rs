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
    mcp-rust-hub --module <skills> [--transport <stdio|http>] [--host <HOST>] [--port <PORT>]

OPTIONS:
    --module <ID>        Modul domain MCP [required] (saat ini: bridge, skills, knowledge, memory)
    --transport <MODE>   stdio | http [default: http]
    --host <HOST>        Bind host untuk HTTP [default: 127.0.0.1]
    --port <PORT>        Bind port untuk HTTP [default: 8006]
    -h, --help           Tampilkan bantuan ini
    -V, --version        Tampilkan versi
";

struct Cli {
    module: String,
    transport: String,
    host: String,
    port: u16,
}

impl Cli {
    fn parse(args: impl Iterator<Item = String>) -> Result<Self, String> {
        let mut args = args;
        let mut module = String::new();
        let mut transport = "http".to_string();
        let mut host = "127.0.0.1".to_string();
        let mut port: u16 = 8006;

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
            "modul '{}' belum tersedia; modul Gelombang 1 yang aktif saat ini: bridge, skills, knowledge, memory",
            cli.module
        )
    })?;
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
            tracing::info!(module = module.id(), %addr, "mcp-rust-hub http siap");
            axum::serve(listener, http::router(hub)).await?;
            Ok(())
        }
        other => Err(format!("transport tidak didukung: {other}").into()),
    }
}
