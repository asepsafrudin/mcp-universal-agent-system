# 09-proposals — Proposal Fitur & Perubahan

Folder ini berisi dokumen usulan teknis untuk pengembangan fitur baru atau perubahan arsitektur besar dalam ekosistem MCP Unified.

## 📋 Konten Utama

- **[01-executive-summary.md](./01-executive-summary.md)**: Ringkasan eksekutif seluruh sistem.
- **[02-semantic-office-self-healing-roadmap.md](./02-semantic-office-self-healing-roadmap.md)**: Proposal & Roadmap Sistem Dokumen Semantik & Self-Healing.
- **[03-hybrid-browser-orchestration.md](./03-hybrid-browser-orchestration.md)**: Proposal & Arsitektur Hybrid Browser Orchestration (Playwright + agent-browser).
- **[09-roadmap.md](./09-roadmap.md)**: Peta jalan pengembangan.
- **[11-autonomous-task-scheduler.md](./11-autonomous-task-scheduler.md)**: Proposal scheduler tugas otonom.
- **[12-legal-agent-enhancement.md](./12-legal-agent-enhancement.md)**: Peningkatan agent hukum/legal.
- **[13-langgraph-ide-integration-plan.md](./13-langgraph-ide-integration-plan.md)**: Rencana integrasi LangGraph ke Agentic IDE (Cline/Kimi).
- **[openhands_integration.md](./openhands_integration.md)**: Integrasi dengan OpenHands.
- **[korespondensi-ai-injection.md](./korespondensi-ai-injection.md)**: Proposal injeksi AI pada sistem korespondensi.
- **[spatial-ocr-intelligence-roadmap.md](./spatial-ocr-intelligence-roadmap.md)**: Roadmap kecerdasan OCR spasial & hubungan referensi.
- **[15-mcp-ula-srikandi-disposisi-roadmap.md](./15-mcp-ula-srikandi-disposisi-roadmap.md)**: Roadmap otomasi input registrasi SRIKANDI & cetak Lembar Disposisi via kolaborasi `servers/ula` dan `servers/office`.
- **[16-pemisahan-submodul-satria-dan-hasanah-bot.md](./16-pemisahan-submodul-satria-dan-hasanah-bot.md)**: Arsitektur & rencana implementasi pemisahan sub-modul `satria` (Kedinasan Kemendagri) dan `hasanah` (Komunitas/Keamanan Perumahan GHS) pada `services/ai-orchestrator`.
- **[17-migrasi-langgraph-ke-maf-dan-agent-harness.md](./17-migrasi-langgraph-ke-maf-dan-agent-harness.md)**: Arsitektur & rencana implementasi bertahap migrasi orkestrator LangGraph ke Microsoft Agent Framework (`agent_framework` v1.19.0 / MAF) berbasis 5 pilar Agent Harness.
- **[18-librechat-gemini-ux-audit-dan-rencana-implementasi.md](./18-librechat-gemini-ux-audit-dan-rencana-implementasi.md)**: Hasil audit UX `librechat.yaml` (`satria-riset`, `satria-naskah`, `satria-audit`, `satria-build`), temuan backend `mcp-office`/`satria-mcp`, saran perbaikan, dan rencana implementasi bertahap pola Gemini Chat.
- **[19-arsitektur-rbac-lintas-kanal-wa-librechat-srikandi-resilience.md](./19-arsitektur-rbac-lintas-kanal-wa-librechat-srikandi-resilience.md)**: Blueprint arsitektur penyatuan identitas & RBAC berbasis struktur organisasi lintas WhatsApp Bot dan LibreChat Workspace untuk ketahanan bisnis (*Srikandi Resilience*).
- **[20-agent-skills-discovery-and-measurement-plan.md](./20-agent-skills-discovery-and-measurement-plan.md)**: Proposal penyatuan discovery Agent Skills lintas harness, sinkronisasi indeks MCP, tahapan implementasi, dan benchmark dampak agent.
- **[21-roadmap-penguatan-arsitektur-suite-mcp.md](./21-roadmap-penguatan-arsitektur-suite-mcp.md)**: Roadmap bertahap untuk menyelaraskan dokumentasi, kontrak MCP, kebijakan lintas-server, operasi, data, dan pengalaman developer.
- **[22-rencana-implementasi-rbac-dan-ltm-satria.md](./22-rencana-implementasi-rbac-dan-ltm-satria.md)**: Rencana implementasi terukur pasca-audit RBAC & akses LTM Satria Bot (WhatsApp + LibreChat): 4 fase, 31 langkah, 12 metrik baseline, gerbang G0–G3, matriks ketertelusuran temuan → langkah → metrik, serta rollback per fase.
- **[23-pematangan-backend-pelaporan-sikerja.md](./23-pematangan-backend-pelaporan-sikerja.md)**: Rencana pematangan backend pipeline pelaporan SIKERJA (payload guard, rekonsiliasi state berbasis bukti, kontrak portal, telemetri per baris, diskriminator nomor surat) — 5 fase dengan gate, diturunkan dari insiden injeksi November 2026, plus prompt pembuka sesi lanjutan.
- **[24-roadmap-tooling-inspeksi-dokumen-office.md](./24-roadmap-tooling-inspeksi-dokumen-office.md)**: Roadmap 7 fase tooling inspeksi dokumen Office (`docx_inspect`, `docx_diff`, `pdf_geometry`) dan perbaikan presisi `validate_naskah_dinas_text` untuk sitasi statutori — diturunkan dari kebutuhan verifikasi format Nota Dinas IRH 2027.
- **[25-rencana-konsolidasi-repo-dan-single-source-of-truth.md](./25-rencana-konsolidasi-repo-dan-single-source-of-truth.md)**: Panduan bertahap untuk inventaris read-only, freeze perubahan (tanpa menghentikan layanan), penetapan baseline `mcp/`, pengarsipan selektif, reintegrasi, dan rekonsiliasi dokumentasi single source of truth.
- **[26-decision-record-serena-pool.md](./26-decision-record-serena-pool.md)**: Decision record status **DITANGGUHKAN** untuk pool Serena `8200–8220` (tanpa reservasi port) beserta kriteria aktivasi A1–A5 — diturunkan dari audit TASK-345.
- **[27-penguatan-health-agent-hybrid-maf-dan-alert-wa.md](./27-penguatan-health-agent-hybrid-maf-dan-alert-wa.md)**: Rencana penguatan Health Agent hybrid (Tier 1 deterministik penuh 11 server modular + `:8001` MAF & Tier 2 triase insiden mandiri via MAF OpenRouter), pemulihan runner non-sudo, serta konsolidasi digest alert WhatsApp patuh kebijakan anti-blokir Baileys `K1–K7` (TASK-357).
- **[28-pondasi-rust-dan-crawler-ekosistem-mcp.md](./28-pondasi-rust-dan-crawler-ekosistem-mcp.md)**: Proposal pondasi ekosistem Rust (Cargo workspace, `rust-toolchain.toml`, gate `Makefile`, konfigurasi IDE/agent skill) dan implementasi layanan *web crawler* HTTP sidecar dengan proteksi SSRF untuk `apps/satria-bot` & ekosistem MCP.
- **[29-agentic-task-manager-layer.md](./29-agentic-task-manager-layer.md)**: Proposal lapisan *Agentic Task Manager* di atas *Orchestrator* untuk mengelola siklus penuh dari gagasan (*Stage 0*), *grounding*, *autonomous controlling process* (*closed-loop* & *suspended/resume*), *multi-tasking* terkontrol, hingga *HITL Control Plane*.
- **[30-arsitektur-satria-canvas-dan-sandbox-workspace.md](./30-arsitektur-satria-canvas-dan-sandbox-workspace.md)**: Proposal & arsitektur perluasan definisi **Satria Canvas** (3 Lapisan: Document, Visual, dan Live App Sandbox berbasis referensi `workspace.tar`) beserta peta jalan bertahap Fase 1–3 untuk LibreChat (`:3080`).
- **[31-anti-ai-slop-quality-gate-arsitektur-mcp.md](./31-anti-ai-slop-quality-gate-arsitektur-mcp.md)**: Evaluasi & rancangan adaptasi *Anti-AI Slop Quality Gate* ke arsitektur MCP Unified Hub (validator domain `office`/`legal`, *quality gate* di `servers/orchestrator/executor.py`, dan playbook agent; menolak *middleware blocker* global pada `call_tool()`).
- **[32-adopsi-mcp-execution-engine-rust.md](./32-adopsi-mcp-execution-engine-rust.md)**: Evaluasi & proposal adopsi `mcp-execution-engine` (Rust, MCP `stdio`) sebagai *ephemeral sandboxed code runner* (JS/TS/Python) di `services/mcp-execution-engine/` untuk ekosistem coder agent.
- **[33-adopsi-oar-ocr-rust.md](./33-adopsi-oar-ocr-rust.md)**: Evaluasi & proposal adopsi engine OCR berbasis Rust (`oar-ocr`) untuk akselerasi ekstraksi dokumen lokal hemat biaya.
- **[34-adopsi-mermaid-svg-rust-renderer.md](./34-adopsi-mermaid-svg-rust-renderer.md)**: Evaluasi & proposal adopsi renderer Mermaid-ke-SVG berbasis Rust untuk pipeline visualisasi deterministik bebas headless browser.
- **[35-custom-interactive-form-librechat.md](./35-custom-interactive-form-librechat.md)**: Proposal & PRD v1.1 **Custom Interactive Form** pada LibreChat `v0.8.9` (Native React Renderer 8 jenis field via pola Host–Slot `client/src`, Top-Level Row Hoisting anti-auto-collapse, rekonsiliasi state tahan scroll/reload tanpa ubah DB, serta strategi overlay build container `:3080`).
- **[36-peningkatan-agentic-satria-sakip-mr-fraud-risk.md](./36-peningkatan-agentic-satria-sakip-mr-fraud-risk.md)**: Proposal peningkatan kemampuan agentic **Satria (LibreChat)** yang mengintegrasikan domain **SAKIP/LKjIP**, **Manajemen Risiko (SPIP Form 1–9)**, dan ***Fraud Risk* (Permendagri 9/2025)** melalui 3 validator deterministik di `servers/office/` serta penguatan *routing* 5 persona aktif.
- **[37-workbench-verifikasi-visual-ocr-produk-hukum-bangda.md](./37-workbench-verifikasi-visual-ocr-produk-hukum-bangda.md)**: Proposal modal indeks `Produk Hukum Bangda` dan *Workbench* Verifikasi Visual Diff OCR pada `korespondensi-server` (FastAPI + React) dengan layer kurasi terpisah (`verified/<file_id>.json`) untuk mitigasi *noise* OCR dan gerbang HITL.

## 📖 Related Documentation

- **Arsitektur** → [`../02-architecture/`](../02-architecture/)
- **Development** → [`../03-development/`](../03-development/)
