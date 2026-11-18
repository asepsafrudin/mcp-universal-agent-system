# MCP Unified Active Stack Overview

> Dokumen referensi tumpukan server dan domain MCP aktif di workspace `/home/aseps/MCP`.
> File ini dirujuk oleh `AGENTS.md` untuk memisahkan daftar inventaris tools dari aturan inti agen.

## 1. Arsitektur Dual-Transport & Tumpukan Server Aktif

Workspace `/home/aseps/MCP` mengadopsi arsitektur dual-transport:
1. **Suite Server Modular (`servers/`)**: Suite mikro-server independen yang ringan, dipanggil via runner generic `servers.stdio_runner <domain>` untuk stdio IDE (Antigravity, Cline, Command Code).
2. **Monolitik Daemon (`core/mcp-unified`)**: Daemon background persistent via systemd (`mcp-unified.service`) di port 8000 SSE untuk otomasi persuratan dan integrasi eksternal.

| Server Identifier | Transport | Command / Endpoint | Fungsi & Kapabilitas Utama |
| :--- | :---: | :--- | :--- |
| **`mcp-core-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner core` | Filesystem guards, safe shell runner, rate limiter, http request (12 tools) |
| **`mcp-memory-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner memory` | Long-term memory WAL SQLite + sqlite-vec di `storage/admin_data/memory_v2.db` (6 tools) |
| **`mcp-knowledge-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner knowledge` | Workspace RAG, indexing, chunking & hybrid retrieval di `storage/admin_data/knowledge_v2.db` (5 tools) |
| **`mcp-skills-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner skills` | Procedural memory & reusable skill registry semantic recall (7 tools) |
| **`mcp-office-server`** | `stdio` / `sse` | `.venv/bin/python -m servers.stdio_runner office` (`:8017`) | Primitif manipulasi dokumen murni (`shared.office`: DOCX, XLSX, PDF) & kaskade nota dinas (18 tools) |
| **`mcp-ula-server`** | `stdio` / `sse` | `.venv/bin/python -m servers.stdio_runner ula` (`:8018`) | ULA SOP & non-SRIKANDI intake, SLA tracker, pre-check, dan rekapitulasi harian (9 tools) |
| **`mcp-legal-server`** | `stdio` / `sse` | `.venv/bin/python -m servers.stdio_runner legal` (`:8019`) | Riset hukum Vane AI, uji hierarki UU 12/2011, analisis kewenangan UU 23/2014, matriks harmonisasi, dan Legal Opinion IRAC (7 tools) |
| **`mcp-bridge-server`** | `stdio` | `.venv/bin/python -m servers.stdio_runner bridge` | Integrasi eksternal terpadu: Telegram, Gmail, Gemini, Vision OCR, Mikrotik (17 tools) |
| **`mcp-github-bridge`** | `stdio` | `bash scripts/ops/run_github_bridge.sh` | 15 tools manajemen repositori, issues, PRs, dan commits GitHub |
| **`mcp-supabase-bridge`** | `stdio` | `bash scripts/ops/run_supabase_bridge.sh` | 10 tools manipulasi tabel, SQL query, RPC Supabase |
| **`mcp-unified-sse`** | `sse` | `http://localhost:8000/sse` | ⛔ **RETIRED / DEPRECATED** (Dinonaktifkan permanen, digantikan oleh suite `servers/`) |
| **`mcp-unified`** | `stdio` | `.venv/bin/python scripts/ops/run_mcp_unified_stdio.py` | ⛔ **RETIRED / ARCHIVED** (Legacy monolitik) |
| **`rust-mcp-filesystem`** | `stdio` | `npx @rustmcp/rust-mcp-filesystem` | Utilitas filesystem berkecepatan tinggi bawaan IDE |

## 2. Pemisahan Domain & "Code is Code, Data is Storage"
- **Office Engine**: Logika manipulasi murni berada di `shared/office/` (`shared.office`), decoupled dari runtime monolitik `core/mcp-unified`.
- **Database Kanonik**:
  - Memory SQLite: `storage/admin_data/memory_v2.db`
  - Knowledge SQLite: `storage/admin_data/knowledge_v2.db`
  - PostgreSQL Relasional: Port 5433 / `mcp_knowledge` (user `mcp_user`)
- **Manifest Otoritatif**: `config/modular-servers.json` (Single Source of Truth port & server ID).
