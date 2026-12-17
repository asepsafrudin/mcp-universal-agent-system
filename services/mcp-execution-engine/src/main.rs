//! MCP Execution Engine — stdio entrypoint.
//!
//! Transport contract: **stdout carries JSON-RPC traffic only** (one JSON
//! object per line). Every log line goes to stderr, which MCP clients either
//! surface or discard — never both streams mixed.

use std::path::PathBuf;
use std::time::Duration;

use tokio::io::{AsyncBufReadExt, AsyncWriteExt, BufReader};
use tracing::info;
use tracing_subscriber::EnvFilter;

use mcp_execution_engine::protocol::handler::McpServer;
use mcp_execution_engine::sandbox::SandboxConfig;

const HELP: &str = "\
mcp-execution-engine — sandboxed JS/TS & Python execution over MCP (stdio)

USAGE:
    mcp-execution-engine [OPTIONS]

OPTIONS:
    --workspace <PATH>   Root directory for sandbox workspaces
                         [env: MCP_WORKSPACE_ROOT] [default: ./workspace]
    --timeout <SECS>     Default execution timeout in seconds
                         [env: MCP_EXEC_TIMEOUT_SECS] [default: 10]
    -h, --help           Print this help
    -V, --version        Print version
";

struct Cli {
    workspace: PathBuf,
    timeout_secs: u64,
}

impl Cli {
    fn parse(args: impl Iterator<Item = String>) -> Result<Self, String> {
        let mut workspace = std::env::var("MCP_WORKSPACE_ROOT")
            .map(PathBuf::from)
            .unwrap_or_else(|_| PathBuf::from("workspace"));
        let mut timeout_secs = std::env::var("MCP_EXEC_TIMEOUT_SECS")
            .ok()
            .and_then(|raw| raw.parse().ok())
            .unwrap_or(SandboxConfig::DEFAULT_TIMEOUT_SECS);

        let mut args = args;
        while let Some(arg) = args.next() {
            match arg.as_str() {
                "--workspace" => {
                    let value = args.next().ok_or("--workspace requires a value")?;
                    workspace = PathBuf::from(value);
                }
                "--timeout" => {
                    let value = args.next().ok_or("--timeout requires a value")?;
                    timeout_secs = value
                        .parse()
                        .map_err(|_| format!("invalid --timeout value: '{value}'"))?;
                }
                "-h" | "--help" => {
                    print!("{HELP}");
                    std::process::exit(0);
                }
                "-V" | "--version" => {
                    println!("mcp-execution-engine {}", env!("CARGO_PKG_VERSION"));
                    std::process::exit(0);
                }
                other => return Err(format!("unknown argument: '{other}' (try --help)")),
            }
        }

        Ok(Self {
            workspace,
            timeout_secs,
        })
    }
}

#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    init_tracing();

    let cli = match Cli::parse(std::env::args().skip(1)) {
        Ok(cli) => cli,
        Err(message) => {
            eprintln!("error: {message}");
            std::process::exit(2);
        }
    };

    let mut config = SandboxConfig::new(cli.workspace);
    config.default_timeout =
        Duration::from_secs(cli.timeout_secs.clamp(1, SandboxConfig::MAX_TIMEOUT_SECS));

    std::fs::create_dir_all(&config.workspace_root)?;
    config.workspace_root = std::fs::canonicalize(&config.workspace_root)?;

    info!(
        version = env!("CARGO_PKG_VERSION"),
        workspace = %config.workspace_root.display(),
        default_timeout_secs = config.default_timeout.as_secs(),
        "starting mcp-execution-engine (stdio)"
    );

    let server = McpServer::new(config);
    serve_stdio(&server).await
}

/// Pump newline-delimited JSON between stdin and stdout until EOF.
///
/// Requests are handled sequentially: tool execution is bounded by design
/// (hard timeout), so serialization keeps output ordering deterministic. If
/// throughput becomes a concern, handlers can move to `tokio::spawn` with a
/// single-writer channel for stdout.
async fn serve_stdio(server: &McpServer) -> Result<(), Box<dyn std::error::Error>> {
    let mut lines = BufReader::new(tokio::io::stdin()).lines();
    let mut stdout = tokio::io::stdout();

    while let Some(line) = lines.next_line().await? {
        if let Some(response) = server.handle_line(&line).await {
            stdout.write_all(response.as_bytes()).await?;
            stdout.write_all(b"\n").await?;
            stdout.flush().await?;
        }
    }

    info!("stdin closed; shutting down");
    Ok(())
}

fn init_tracing() {
    // stdout is reserved for the protocol; logs always go to stderr.
    let filter = EnvFilter::try_from_env("MCP_LOG").unwrap_or_else(|_| EnvFilter::new("info"));
    tracing_subscriber::fmt()
        .with_env_filter(filter)
        .with_writer(std::io::stderr)
        .with_target(false)
        .init();
}
