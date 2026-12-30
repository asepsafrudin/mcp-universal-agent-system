//! Modul `orchestrator` — port Rust server MCP Orchestrator (11 tool: planning via
//! Decision Server, execution with retry/fallback, task manager dengan HITL approval).

pub mod client;
pub mod config;
pub mod executor;
pub mod quality;
pub mod service;
pub mod store;
pub mod tools;

pub fn init() -> Result<(), String> {
    // Initialize task store schema
    let _ = store::TaskStore::new()?;
    Ok(())
}
