//! Modul `skills` — port Rust server MCP Skills (7 tool).

pub mod db;
pub mod registry_loader;
pub mod tools;

pub fn init() -> Result<(), String> {
    db::init_database().map_err(|err| err.to_string())
}
