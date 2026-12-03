# 02-architecture — Arsitektur Sistem

Dokumentasi arsitektur untuk MCP Unified Server mencakup system design, data flow, dan komponen-komponen utama.

## 📋 Konten

| File | Deskripsi |
|------|-----------|
| [`01-system-overview.md`](./01-system-overview.md) | Overview arsitektur dan komponen utama |
| [`02-data-flow.md`](./02-data-flow.md) | Alur data dan workflow sistem |
| [`03-dependency-rules.md`](./03-dependency-rules.md) | Aturan dependensi antar komponen |
| [`04-browser-orchestrator.md`](./04-browser-orchestrator.md) | Arsitektur integrasi Browser Orchestrator (Playwright & agent-browser) |
| [`05-dashtu-supd-ii.md`](./05-dashtu-supd-ii.md) | Arsitektur layanan DASHTU SUPD II |
| [`05-ide-langgraph-agent.md`](./05-ide-langgraph-agent.md) | Arsitektur IDE Hybrid Router berbasis LangGraph |
| [`10-satria-mcp-adapter-and-resilience.md`](./10-satria-mcp-adapter-and-resilience.md) | Arsitektur SATRIA MCP Client Adapter, Circuit Breaker, & Prometheus Telemetri |
| [`15-sistem-evaluasi-uu23-portal.md`](./15-sistem-evaluasi-uu23-portal.md) | Arsitektur Sistem Informasi Evaluasi & Revisi UU 23/2014 (portal konsultasi & intelijen kebijakan) |
| [`16-pemetaan-sotk-bangda-urusan-konkuren.md`](./16-pemetaan-sotk-bangda-urusan-konkuren.md) | Pemetaan SOTK Ditjen Bina Bangda terhadap 32 urusan pemerintahan konkuren |
| [`17-lineage-modular-mcp-vs-kimi.md`](./17-lineage-modular-mcp-vs-kimi.md) | Lineage `services/modular-mcp` ↔ repo publik `multiple-mcp-server-by-kimi` (bukti, perbandingan 13 dimensi, cacat warisan) |
| [`18-satria-activity-log-retention.md`](./18-satria-activity-log-retention.md) | Kebijakan retensi & akses log interaksi SATRIA (tool `read_activity_log`, TASK-157) |
| [`19-korespondensi-dim-daerah-frontend.md`](./19-korespondensi-dim-daerah-frontend.md) | Integrasi frontend modul Sarmak Pemda (`evaluasi-uu23`): konsolidasi 16 baris, validasi skema & staleness, catatan nomor surat |
| [`20-agentic-enforcement-hardening.md`](./20-agentic-enforcement-hardening.md) | Penguatan penegakan agentic coding: loader `AGENTS.md`, hook Command Code, gate `make gate`, drift-test manifest/hooks, stack kanonik (Fase 1–6) |
| [`22-platform-ai-satria-librechat-mcp.md`](./22-platform-ai-satria-librechat-mcp.md) | Cetak biru & laporan Fase 0 Platform AI Berdaulat (LibreChat + `satria-mcp` + FerretDB/PostgreSQL + integrasi JEV/MAF/Vane/`mcp-ula`) |
| [`23-the-factory-architecture-dan-ekosistem-workspace.md`](./23-the-factory-architecture-dan-ekosistem-workspace.md) | **The Factory Architecture**: Blueprint mesin pemroduksi perangkat lunak 6-layer (Substrat ke Produk), integrasi MAF, pemisahan mode Builder vs Resident, dan ekosistem `workspace/` |
| [`24-evaluasi-arsitektur-mcp-unified-dan-rencana-migrasi.md`](./24-evaluasi-arsitektur-mcp-unified-dan-rencana-migrasi.md) | **Evaluasi Arsitektur `core/mcp-unified` & Rencana Migrasi**: Hasil audit empiris ketergantungan port 8000, klasifikasi 276 tools, dan rencana transisi penuh ke suite modular `servers/` |
| [`25-kepemilikan-dan-siklus-hidup-data.md`](./25-kepemilikan-dan-siklus-hidup-data.md) | **Kepemilikan & Siklus Hidup Data (Roadmap Fase 4)**: matriks 14 storage → pemilik skema → path/DSN → backup & retensi, klasifikasi runtime/uji/artefak/konfigurasi, isolasi namespace, migrasi + rollback SQLite/PostgreSQL, prosedur snapshot dan uji restore (`audit_data_ownership.py`, `sqlite_snapshot.py`) |
| [`26-alur-developer-satu-jalur.md`](./26-alur-developer-satu-jalur.md) | **Alur Developer Satu Jalur (Fase 5 F5.2)**: persiapan tanpa `sudo`, smoke check `dev_smoke.py`, menjalankan satu server (stdio/HTTP), tes kontrak, health, gate, dan troubleshooting terverifikasi (`Invalid host header`, `/tools` 0 karena lifespan) |
| [`26-kontrak-tool-dev-mcp.md`](./26-kontrak-tool-dev-mcp.md) | **Kontrak Tool Dev MCP (TASK-345 Fase 1)**: skema 5 tool (`run_tests`, `run_lint`, `apply_patch`, `git_status`, `git_commit`), taksonomi kode error fail-closed, batas output/timeout, audit JSONL, dan matriks RBAC `admin_system` |
| [`27-rbac-dan-ltm-runbook.md`](./27-rbac-dan-ltm-runbook.md) | **Runbook RBAC & LTM**: matriks peran/capability, alur identitas lintas kanal, konvensi namespace, rotasi kredensial, status & langkah RLS (DBA), audit logging, prosedur insiden, dan verifikasi rutin |

## 🏗️ System Overview

```mermaid
flowchart TD
    subgraph "Layer 4: Agents (Decision)"
        A1[Code Agent]
        A2[Research Agent]
        A3[Admin Agent]
    end
    
    subgraph "Layer 3: Skills (Intelligence)"
        S1[Planning Skill]
        S2[Coding Skill]
        S3[Research Skill]
    end
    
    subgraph "Layer 2: Tools (Execution)"
        T1[File Tools]
        T2[Shell Tools]
        T3[Database Tools]
    end
    
    subgraph "Layer 1: Core (Foundational)"
        C1[Task/Context]
        C2[Registry]
        C3[Observability]
    end
    
    subgraph "Storage Layer"
        M1[(PostgreSQL<br/>LTM)]
        M2[(Redis<br/>Working)]
    end
    
    A1 & A2 & A3 --> S1 & S2 & S3
    S1 & S2 & S3 --> T1 & T2 & T3
    T1 & T2 & T3 --> C1 & C2 & C3
    S1 & S2 & S3 -.-> M1 & M2
```

## 🧩 Komponen Utama

Sistem beroperasi dalam 4 lapisan (Layered Architecture):

### Layer 4: Agents (`agents/`)
- **Decision Making**: Menentukan tujuan dan strategi berdasarkan permintaan user.
- **Profiles**: Code Agent, Research Agent, Admin Agent.

### Layer 3: Skills (`skills/`)
- **Intelligence**: Komposisi tool untuk mencapai sub-goal.
- **Components**: Planning, Healing, Coding Analysis, Vane Research.

### Layer 2: Tools (`tools/`)
- **Execution**: Operasi konkret I/O (File, Shell, DB).
- **Security**: Validasi whitelist dan sandbox.

### Layer 1: Core (`core/`)
- **Foundational**: Definisi `Task`, `Context`, `Registry`, dan `Observability`.
- **Zero-Dependency**: Tidak bergantung pada layer di atasnya.

## 🔄 Data Flow

Lihat detail lengkap di [`02-data-flow.md`](./02-data-flow.md):

1. **Autonomous Workflow**: User Request → Planner → Scheduler → Execution
2. **Memory Workflow**: Context Storage → Retrieval → Learning Loop
3. **Multi-Agent Workflow**: CrewAI collaboration dengan memory backend

## 🛡️ Security Architecture

- **Shell Whitelist**: Explicit allowed commands only
- **Path Validation**: Sandbox path restriction
- **Namespace Isolation**: Cross-project contamination prevention
- **Circuit Breaker**: Failure protection

## 📖 Related Documentation

- **Database Schema** → [`06-database/`](../06-database/)
- **Development Guide** → [`03-development/`](../03-development/)
- **Integrations** → [`05-integrations/`](../05-integrations/)
