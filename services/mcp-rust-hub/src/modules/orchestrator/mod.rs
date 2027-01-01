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
    let store = store::TaskStore::new()?;
    let svc = service::TaskManagerService::with_store(store);
    let _ = svc.recover_interrupted("startup")?;
    Ok(())
}
