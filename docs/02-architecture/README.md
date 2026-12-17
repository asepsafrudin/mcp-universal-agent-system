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
| [`17-lineage-modular-mcp-vs-kimi.md`](./17-lineage-modular-mcp-vs-kimi.md) | Catatan lineage historis `services/modular-mcp` ↔ repo publik `multiple-mcp-server-by-kimi` (bukan panduan stack aktif) |
| [`18-satria-activity-log-retention.md`](./18-satria-activity-log-retention.md) | Kebijakan retensi & akses log interaksi SATRIA (tool `read_activity_log`, TASK-157) |
| [`19-korespondensi-dim-daerah-frontend.md`](./19-korespondensi-dim-daerah-frontend.md) | Integrasi frontend modul Sarmak Pemda (`evaluasi-uu23`): konsolidasi 16 baris, validasi skema & staleness, catatan nomor surat |
| [`20-agentic-enforcement-hardening.md`](./20-agentic-enforcement-hardening.md) | Penguatan penegakan agentic coding: loader `AGENTS.md`, hook Command Code, gate `make gate`, drift-test manifest/hooks, stack kanonik (Fase 1–6) |
| [`22-platform-ai-satria-librechat-mcp.md`](./22-platform-ai-satria-librechat-mcp.md) | Cetak biru & laporan Fase 0 Platform AI Berdaulat (LibreChat + `satria-mcp` + FerretDB/PostgreSQL + integrasi JEV/MAF/Vane/`mcp-ula`) |
| [`23-the-factory-architecture-dan-ekosistem-workspace.md`](./23-the-factory-architecture-dan-ekosistem-workspace.md) | **The Factory Architecture**: Blueprint mesin pemroduksi perangkat lunak 6-layer (Substrat ke Produk), integrasi MAF, pemisahan mode Builder vs Resident, dan ekosistem `workspace/` |
| [`24-evaluasi-arsitektur-mcp-unified-dan-rencana-migrasi.md`](./24-evaluasi-arsitektur-mcp-unified-dan-rencana-migrasi.md) | **Catatan historis migrasi** dari `core/mcp-unified` ke `servers/`; status retirement final ditambahkan di bagian pembuka, sementara audit dan rencana lama dipertahankan sebagai arsip konteks |
| [`25-kepemilikan-dan-siklus-hidup-data.md`](./25-kepemilikan-dan-siklus-hidup-data.md) | **Kepemilikan & Siklus Hidup Data (Roadmap Fase 4)**: matriks 14 storage → pemilik skema → path/DSN → backup & retensi, klasifikasi runtime/uji/artefak/konfigurasi, isolasi namespace, migrasi + rollback SQLite/PostgreSQL, prosedur snapshot dan uji restore (`audit_data_ownership.py`, `sqlite_snapshot.py`) |
| [`26-alur-developer-satu-jalur.md`](./26-alur-developer-satu-jalur.md) | **Alur Developer Satu Jalur (Fase 5 F5.2)**: persiapan tanpa `sudo`, smoke check `dev_smoke.py`, menjalankan satu server (stdio/HTTP), tes kontrak, health, gate, dan troubleshooting terverifikasi (`Invalid host header`, `/tools` 0 karena lifespan) |
| [`26-kontrak-tool-dev-mcp.md`](./26-kontrak-tool-dev-mcp.md) | **Kontrak Tool Dev MCP (TASK-345 Fase 1)**: skema 5 tool (`run_tests`, `run_lint`, `apply_patch`, `git_status`, `git_commit`), taksonomi kode error fail-closed, batas output/timeout, audit JSONL, dan matriks RBAC `admin_system` |
| [`27-rbac-dan-ltm-runbook.md`](./27-rbac-dan-ltm-runbook.md) | **Runbook RBAC & LTM**: matriks peran/capability, alur identitas lintas kanal, konvensi namespace, rotasi kredensial, status & langkah RLS (DBA), audit logging, prosedur insiden, dan verifikasi rutin |
| [`28-tata-kelola-perubahan-arsitektur-mcp.md`](./28-tata-kelola-perubahan-arsitektur-mcp.md) | **Tata Kelola Perubahan Arsitektur MCP dan Repository**: owner/RACI, SSOT, siklus RFC/keputusan-task-PR-release, sinkronisasi upstream/submodule, docs/tasks, gate, dan Definition of Done |
| [`30-mcp-execution-engine.md`](./30-mcp-execution-engine.md) | **MCP Execution Engine (Rust)**: sandbox eksekusi JS/TS/Python via stdio, kontrak tool, batas isolasi terverifikasi, build/registrasi klien, dan runbook troubleshooting |

## 🏗️ Arsitektur MCP Aktif

```mermaid
flowchart TD
    IDE[IDE / klien MCP] -->|stdio, on-demand| RUNNER[servers.stdio_runner]
    RUNNER --> SERVERS[11 server domain di servers/]
    CLIENT[Konsumen service-to-service terdaftar] -->|HTTP / SSE selektif| SERVERS
    MANIFEST[config/modular-servers.json] --> RUNNER
    MANIFEST --> SERVERS
    SERVERS --> DATA[(Storage dan dependensi per domain)]
    RETIRED[core/mcp-unified :8000<br/>RETIRED] -. bukan runtime aktif .-> CLIENT
```

`config/modular-servers.json` menjadi sumber otoritatif identitas, port, dependensi,
dan mode operasi server. Konfigurasi IDE di `.mcp.json` menjalankan domain melalui
stdio; HTTP persisten hanya digunakan oleh konsumen yang membutuhkannya. Office,
ULA, dan Legal juga menyediakan SSE. Keberadaan port pada manifest bukan berarti
semua server harus selalu berjalan sebagai daemon.

Monolit `core/mcp-unified` dan port `:8000` telah dipensiunkan pada 25 November
2026 (TASK-314). Submodule `core/` tetap ada sebagai repositori terpisah; yang
dipensiunkan adalah runtime monolitiknya, bukan seluruh submodule tersebut.

Untuk langkah menjalankan server atau memeriksa arsitektur, gunakan [alur developer satu jalur](./26-alur-developer-satu-jalur.md), [ikhtisar stack MCP aktif](../generated/mcp-stack.md), dan [manifest server](../../config/modular-servers.json).

## 📖 Related Documentation

- **Database Schema** → [`06-database/`](../06-database/)
- **Development Guide** → [`03-development/`](../03-development/)
- **Integrations** → [`05-integrations/`](../05-integrations/)
