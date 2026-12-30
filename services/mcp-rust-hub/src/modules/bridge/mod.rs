//! Modul `bridge` — port Rust server MCP Bridge (17 tool: Gmail, Telegram, Gemini,
//! Vision, MikroTik REST/SSH) dengan credential layer redaction-first.

pub mod credentials;
pub mod gemini;
pub mod gmail;
pub mod mikrotik;
pub mod pyutil;
pub mod telegram;
pub mod tools;
pub mod vision;

pub fn init() -> Result<(), String> {
    Ok(())
}
