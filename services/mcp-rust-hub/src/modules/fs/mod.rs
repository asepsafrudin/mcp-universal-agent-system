//! Modul `fs` — toolset `octofs` (8 tool) hasil port `rust/fs-mcp` repo publik
//! `multiple-mcp-server-by-kimi` (commit `d522be9`), diadaptasi ke `mcp-rust-hub`.
//!
//! Aditif: tidak mengganti tool `servers/core` Python (22 tool).

pub mod audit;
pub mod config;
pub mod engine;
pub mod hindsight;
pub mod sandbox;
pub mod tools;

#[cfg(test)]
pub(crate) mod testutil;

pub fn init() -> Result<(), String> {
    // Stateless: sandbox divalidasi per panggilan lewat `config::load()`.
    Ok(())
}
