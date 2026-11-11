# MCP Unified Active Stack Overview

> Dokumen referensi tumpukan server dan domain MCP aktif di workspace `/home/aseps/MCP`.
> File ini dirujuk oleh `AGENTS.md` v4.0 untuk memisahkan daftar inventaris tools dari aturan inti agen.

## 1. Stack MCP Server Aktif

| Server Identifier | Transport | Command / Executable | Fungsi & Kapabilitas |
| :--- | :---: | :--- | :--- |
| **`mcp-unified`** | `stdio` | `.venv/bin/python scripts/run_mcp_unified_stdio.py` | Server utama mengorkestrasi ±275 tools bawaan (MemForge, Office, Legal, Vision/OCR, System) |
| **`mcp-unified-sse`** | `sse` | `http://localhost:8000/sse` | Persistent daemon systemd untuk integrasi background persistent |
| **`mcp-github-bridge`** | `stdio` | `bash services/modular-mcp/scripts/run_github_bridge.sh` | 15 tools manajemen GitHub (repo, issues, PRs, commits) |
| **`mcp-supabase-bridge`** | `stdio` | `bash services/modular-mcp/scripts/run_supabase_bridge.sh` | 10 tools manajemen database Supabase (tables, SQL, RPC) |
| **`rust-mcp-filesystem`** | `stdio` | `npx @rustmcp/rust-mcp-filesystem` | Operasi filesystem berkecepatan tinggi |

## 2. Domain Kapabilitas Utama `mcp-unified`
- **Agentic Memory (MemForge Native)**: `agent_remember`, `agent_recall`, `agent_forget`, `agent_memory_stats`
- **Document & Office Suite**: Manipulasi DOCX, XLSX, PDF, PPTX (42 tools)
- **Legal & Legislative**: 6 Dimensi BPHN, 7 Pilar DIM v2.0, verifikasi SPM & yurisdiksi
- **Vision & Multi-Tier OCR**: Google Cloud Vision, OpenRouter Gemini 2.5 Flash, docTR lokal, RunPod Serverless GPU
- **Persuratan Srikandi & Browser**: Pengambilan surat dinas dan pemecahan CAPTCHA otomatis
- **Search & Research**: Vane Agentic Search Engine v2, SearxNG failover

