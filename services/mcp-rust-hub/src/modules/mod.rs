//! Implementasi modul per server MCP. Gelombang 1: `skills` (pilot), lalu `knowledge`,
//! `memory`, `bridge`, `orchestrator`. Gelombang 2: `document` (pilot, TASK-370).

pub mod bridge;
pub mod core;
pub mod document;
pub mod fs;
pub mod knowledge;
pub mod legal;
pub mod memory;
pub mod office;
pub mod orchestrator;
pub mod skills;
pub mod ula;

use crate::outcome::ToolOutcome;
use serde_json::Value;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Module {
    Bridge,
    Skills,
    Knowledge,
    Memory,
    Orchestrator,
    Fs,
    Document,
    Core,
    Legal,
    Ula,
    Office,
}

impl Module {
    pub fn parse(raw: &str) -> Option<Self> {
        match raw.trim().to_ascii_lowercase().as_str() {
            "bridge" => Some(Self::Bridge),
            "skills" => Some(Self::Skills),
            "knowledge" => Some(Self::Knowledge),
            "memory" => Some(Self::Memory),
            "orchestrator" => Some(Self::Orchestrator),
            "fs" => Some(Self::Fs),
            "document" => Some(Self::Document),
            "core" => Some(Self::Core),
            "legal" => Some(Self::Legal),
            "ula" => Some(Self::Ula),
            "office" => Some(Self::Office),
            _ => None,
        }
    }

    pub fn id(self) -> &'static str {
        match self {
            Self::Bridge => "bridge",
            Self::Skills => "skills",
            Self::Knowledge => "knowledge",
            Self::Memory => "memory",
            Self::Orchestrator => "orchestrator",
            Self::Fs => "fs",
            Self::Document => "document",
            Self::Core => "core",
            Self::Legal => "legal",
            Self::Ula => "ula",
            Self::Office => "office",
        }
    }

    pub fn server_info_name(self) -> &'static str {
        match self {
            Self::Bridge => "mcp-bridge-server",
            Self::Skills => "mcp-skills-server",
            Self::Knowledge => "mcp-knowledge-server",
            Self::Memory => "mcp-memory-server",
            Self::Orchestrator => "mcp-orchestrator-server",
            Self::Fs => "mcp-fs-server",
            Self::Document => "mcp-document-server",
            Self::Core => "mcp-core-server",
            Self::Legal => "mcp-legal-server",
            Self::Ula => "mcp-ula-server",
            Self::Office => "mcp-office-server",
        }
    }

    pub fn instructions(self) -> &'static str {
        match self {
            Self::Bridge => {
                "External provider integrations (Gemini, Gmail, MikroTik, Telegram, Vision)"
            }
            Self::Skills => "Procedural memory registry with semantic recall",
            Self::Knowledge => "Workspace RAG with semantic + keyword search",
            Self::Memory => {
                "SQLite workspace memory, PostgreSQL pgvector LTM and read-only public table access"
            }
            Self::Orchestrator => "Multi-server task execution with planning, retry and fallback",
            Self::Fs => {
                "Sandboxed filesystem and read-only git tools (Octofs) for AI coding agents"
            }
            Self::Document => "OCR & PDF processing with structure-aware extraction",
            Self::Core => "Core filesystem, shell, web, git, and Google Drive utilities",
            Self::Legal => "Legal verification, DIM DOCX audit, BPHN 6D, and Vane research tools",
            Self::Ula => {
                "ULA loket intake, SLA tracking, register engine, archive, and SRIKANDI tools"
            }
            Self::Office => {
                "Office primitives (DOCX/XLSX/PDF), naskah dinas, Sakip/MR validators, slides, and canvas"
            }
        }
    }

    /// Pengganti `init_database` Python untuk lifespan.
    pub fn init(self) -> Result<(), String> {
        match self {
            Self::Bridge => bridge::init(),
            Self::Skills => skills::init(),
            Self::Knowledge => knowledge::init(),
            Self::Memory => memory::init(),
            Self::Orchestrator => orchestrator::init(),
            Self::Fs => fs::init(),
            Self::Document => document::init(),
            Self::Core => core::init(),
            Self::Legal => legal::init(),
            Self::Ula => ula::init(),
            Self::Office => office::init(),
        }
    }

    pub fn list_tools(self) -> Result<Vec<Value>, String> {
        match self {
            Self::Bridge => bridge::tools::list_tools(),
            Self::Skills => skills::tools::list_tools(),
            Self::Knowledge => knowledge::tools::list_tools(),
            Self::Memory => memory::tools::list_tools(),
            Self::Orchestrator => orchestrator::tools::list_tools(),
            Self::Fs => fs::tools::list_tools(),
            Self::Document => document::tools::list_tools(),
            Self::Core => core::tools::list_tools(),
            Self::Legal => legal::tools::list_tools(),
            Self::Ula => ula::tools::list_tools(),
            Self::Office => office::tools::list_tools(),
        }
    }

    pub fn call_tool(self, name: &str, arguments: &Value) -> ToolOutcome {
        match self {
            Self::Bridge => bridge::tools::dispatch(name, arguments),
            Self::Skills => skills::tools::dispatch(name, arguments),
            Self::Knowledge => knowledge::tools::dispatch(name, arguments),
            Self::Memory => memory::tools::dispatch(name, arguments),
            Self::Orchestrator => orchestrator::tools::dispatch(name, arguments),
            Self::Fs => fs::tools::dispatch(name, arguments),
            Self::Document => document::tools::dispatch(name, arguments),
            Self::Core => core::tools::dispatch(name, arguments),
            Self::Legal => legal::tools::dispatch(name, arguments),
            Self::Ula => ula::tools::dispatch(name, arguments),
            Self::Office => office::tools::dispatch(name, arguments),
        }
    }
}
