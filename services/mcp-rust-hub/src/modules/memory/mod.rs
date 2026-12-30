//! Modul `memory` — port Rust server MCP Memory (12 tool: MemForge SQLite v2 +
//! PostgreSQL pgvector LTM & read-only db_*).

pub mod db;
pub mod hindsight;
pub mod namespace;
pub mod pg;
pub mod tools;

pub fn init() -> Result<(), String> {
    db::init_database()
}
