# 23 — The Factory Architecture: Blueprint Mesin Pemroduksi Perangkat Lunak Berbasis Ekosistem MCP & Microsoft Agent Framework (MAF)

**Versi:** 1.0  
**Tanggal:** 2026-11-16  
**Status:** DRAFT ARSITEKTUR KANONIK  
**Otoritas:** Tier 3 (Dokumentasi Arsitektur Sistem)

---

## 1. Latar Belakang & Filosofi Arsitektur

Repositori `/home/aseps/MCP` bukan sekadar server perantara (*middleware*) pasif, melainkan sebuah **Pabrik Perangkat Lunak Cerdas (*Autonomous Software Foundry / The Factory*)**. 

Pabrik ini bertugas melahirkan, mengembangkan, menguji, dan memelihara berbagai produk aplikasi domain di dalam direktori `workspace/` (seperti platform Evaluasi UU 23/2014, asisten cerdas SATRIA WhatsApp, dashboard agenda pimpinan SUPD II, hingga bot otomatisasi SIKERJA).

### Filosofi Inti: "Hub and Spoke Context-Scoped Architecture"
> **"Hub is the Engine, Workspace is the Domain, Storage is the Data, and Tasks is the Steering Wheel."**

1. **Hub (`/home/aseps/MCP`)**: Mesin pabrik bersama (*Shared Engine*) yang menyediakan protokol MCP, orkestrator agen, memori vektor, dan gerbang mutu.
2. **Workspace (`workspace/<project>`)**: Produk aplikasi domain mandiri (*Spokes*) yang bertindak sebagai konsumen ramping (*thin consumer*).
3. **Storage (`storage/`)**: Tempat terisolasi bagi seluruh data biner, laporan, backup, dan artefak persisten (Invariant #14: *"Code is Code, Data is Storage"*).
4. **Tasks (`tasks/`)**: Kemudi siklus hidup proyek, rekaman keputusan arsitektur (ADR), dan penjamin ketahanan amnesia (*Cold-Start Resiliency*).

---

## 2. Peta 6 Layer "THE FACTORY": Dari Substrat ke Produk

Arsitektur The Factory mengadopsi struktur berlapis (*layered architecture*) yang memisahkan tanggung jawab secara tegas (*separation of concerns*):

```
┌────────────────────────────────────────────────────────────────────────┐
│               LAYER 5: THE FINISHED PRODUCTS (`workspace/`)            │
│  Aplikasi Domain Nyata: Evaluasi UU 23, SATRIA Bot, DASHTU, Sikerja    │
├────────────────────────────────────────────────────────────────────────┤
│               LAYER 4: EVALUATION & QUALITY GATES (Inspeksi Mutu)      │
│  Anti-AI Slop (frontend_detect), Security Hooks, Drift Gates, Gitleaks │
├────────────────────────────────────────────────────────────────────────┤
│               LAYER 3: ORCHESTRATION & AGENTIC LAYER (Mandor Pabrik)   │
│  Microsoft Agent Framework (MAF), Decision Server, Serena, Swarm       │
├────────────────────────────────────────────────────────────────────────┤
│               LAYER 2: BLUEPRINTS & DOMAIN ENGINES (Bahan Baku Mesin)  │
│  PageModel v2/OCR, 7 Pilar DIM/PUU, Shared Office, Vite/React/FastAPI  │
├────────────────────────────────────────────────────────────────────────┤
│               LAYER 1: COGNITIVE SUBSTRATE (Memori & Pengetahuan)      │
│  MemForge pgvector, Namespace Zero-Leakage, Tri-Tier Documentation     │
├────────────────────────────────────────────────────────────────────────┤
│               LAYER 0: PROTOCOL & RUNTIME ENGINE (Mesin Fisik)         │
│  Modular MCP Servers (stdio/SSE), Linux Systemd, Port/Cron Registry    │
└────────────────────────────────────────────────────────────────────────┘
```

---

### Layer 0: Protocol & Runtime Engine (Fondasi Fisik Hub)
Fondasi infrastruktur yang memastikan seluruh proses berjalan deterministik di mesin lokal:
- **Modular MCP Stdio Runners**: 6 server modular mandiri di `servers/` (`core`, `memory`, `knowledge`, `skills`, `office`, `bridge`) yang dipandu oleh manifes otoritatif `config/modular-servers.json`.
- **Background Daemon SSE**: Backend `core/mcp-unified` melayani panggilan tools berbasis Server-Sent Events (port `8000`).
- **Linux Systemd Unit Generator**: `scripts/ops/generate_systemd_units.py` yang otomatis mengubah skrip/server menjadi unit daemon persisten OS.
- **Port & Cron Registry**: Manifes Tier 1 `config/port-registry.json` (alokasi port 8000–8999) dan `config/cron-registry.json` untuk mencegah tabrakan port jaringan dan rutinitas cron.
- **Secure Network**: Akses remote terenkripsi via Tailscale SSH port kustom `8022` dan Cloudflare Tunnel Manager.

---

### Layer 1: Cognitive Substrate (Sistem Memori & Pengetahuan)
Substrat kognitif yang menjaga agar agen tidak amnesia dan memiliki basis data pengetahuan yang selalu sinkron:
- **MemForge PostgreSQL 16 + pgvector**: Mengelola embedding semantik (384/768 dimensi) pada tabel `memories` dan `knowledge_documents`.
- **Protokol Isolasi Namespace (Zero-Leakage Policy)**: Larangan keras memakai namespace `default`. Memori dipisahkan per domain identitas (`puu:{domain}:{agent}`) dan `shared_tech` untuk rekayasa perangkat lunak.
- **Cache & Working Memory**: SQLite WAL (`shared/cache.py`) dan Redis untuk penyimpanan state ephemeral berlatensi rendah.
- **Tri-Tier Documentation Architecture**: Hierarki otoritas dokumentasi di `docs/README.md` (Tier 0 Kode $\rightarrow$ Tier 1 Manifes Mesin $\rightarrow$ Tier 2 Rulebook $\rightarrow$ Tier 3 Pengetahuan Operasional).

---

### Layer 2: Blueprints & Domain Engines (Bahan Baku & Perkakas Spesialis)
Pustaka spesialis domain tingkat tinggi yang diwarisi oleh proyek di workspace:
- **Universal Document Extractor & PageModel v2**: Mesin ekstraksi naskah digital berpresisi tinggi dengan reading order spasial, sub-cell bounding box, dan interpolasi tabel bersambung.
- **Hierarki Multi-Tier OCR**: Digital Native (Tier 0) $\rightarrow$ Google Cloud Vision / OpenRouter VLM (Tier 1) $\rightarrow$ Local docTR `:8090` (Tier 2) $\rightarrow$ RunPod Serverless GPU (Tier 3 fallback).
- **Legislative Intelligence & PUU Engine**: Taksonomi 7 Pilar DIM v2.0, Analisis 6 Dimensi BPHN, IRAC Legal Opinion, dan validasi hierarki UU 12/2011.
- **Shared Office Primitives (`shared/office/`)**: Pustaka manipulasi Word (`.docx`), Excel (`.xlsx`), dan PDF tanpa ketergantungan runtime MS Office.
- **Skrip Operasional Kanonik**: 46 skrip yang terorganisasi ketat di `scripts/ops/`, `scripts/cron/`, `scripts/etl/`, dan `scripts/maintenance/`.

---

### Layer 3: Orchestration & Agentic Layer (Mandor & Alur Perakitan)
Lapisan kecerdasan yang mengoordinasikan agen dan eksekusi multi-langkah:
- **Microsoft Agent Framework (MAF)** di `core/agent-framework/`:
  - `channel_router.py`: Multi-Channel Router MAF (Web Chat, WhatsApp Baileys, Telegram).
  - `prompt_builder.py`: Dynamic Composable Prompt Builder untuk SATRIA & agen spesialis.
  - `code_agent.py`: In-process Code Execution Engine berbasis MAF (bridge ke OpenHands).
  - `session_store.py` & `mcp_registry.py`: Manajemen sesi persisten dan registry dynamic tool binding.
  - `dual-track-legal-governance`: Arsitektur agen ganda (Track A Perancang Peraturan Ditjen PP & Track B Advokasi/Litigasi BPHN).
- **Decision & Orchestrator Server**: Port 8009 & 8010 dengan inferensi Machine Learning (TF-IDF + Logistic Regression) untuk perutean tugas berlatensi ~1.1 ms dengan circuit breaker anti-hang.
- **Serena Symbol Orchestrator**: Intelijen simbol kode multi-repo berbasis Language Server Protocol (LSP) terhubung ke akselerasi GPU Colab.
- **Native Swarm & Subagents**: Pengendalian paralel subagent (`research`, `browser`, `image-generator`).
- **Task Lifecycle Engine**: Buku kendali `tasks/tasks_manifest.json` dan `tasks/01_active/`.

---

### Layer 4: Evaluation & Quality Gates (Pintu Inspeksi Mutu / "Jev")
Gerbang otomatis penjamin mutu sebelum kode di-commit atau dirilis ke pengguna:
- **Anti-AI Slop Quality Gate**:
  - Skill `frontend-design` (59 Aturan Impeccable).
  - Skrip pemeriksa deterministik `frontend_detect`.
  - Verifikasi screenshot visual via `browser_screenshot` sebelum menyatakan selesai.
- **Command Code Security Hooks**:
  - `guard_shell.py`: Menolak mutlak perintah `sudo` dan operasi destruktif `rm -rf`.
  - `guard_write.py`: Menolak penulisan file `.env` di root dan menegakkan isolasi storage.
  - `secret_scan.py` & `gitleaks`: Menolak commit jika terdeteksi kredensial/API key bocor.
  - `no_ship_gate.py`: Menjaga siklus turn agent tidak menggantung.
- **Deterministic Drift Gates**:
  - `make tasks-check`: Menjamin disk `tasks/*/TASK-*.md` 100% sinkron dengan `tasks_manifest.json`.
  - `make global-rules-check` & `make agents-rules-check`: Menjamin kepatuhan aturan $\le 120$ baris dan 8 Invariant.
- **Test Baseline Suite**: 68 tes pytest unit & integrasi hijau.

---

### Layer 5: The Product Layer (Produk Nyata di `workspace/`)
Aplikasi dan sistem operasional yang dihasilkan oleh The Factory:
1. **`workspace/evaluasi-uu23-2014` & `landingpage`**: Portal interaktif analisis evaluasi UU 23/2014, visualisasi matriks konkuren K1–K4 (778 record pemda), dan tab Teks Gambar.
2. **`apps/satria-bot` (sebelumnya `workspace/satria-bot`) & `satria-billing`**: Asisten virtual pimpinan dan ASN Ditjen Bangda via WhatsApp Baileys dengan integrasi RAG regulasi dan whitelist pengiriman PDF.
3. **`workspace/DASHTU-SUPD-II`**: Dashboard kalender agenda pimpinan SUPD II dan monitoring disposisi surat masuk.
4. **`workspace/sikerja_kemendagri`**: Bot injeksi laporan kinerja harian ke portal resmi Kemendagri berbasis Playwright.
5. **`workspace/SIP-DADES`**: Sistem informasi data dan pelaporan keuangan pemerintahan desa.
6. **`workspace/nspk-registry` & `ula-sop-discovery`**: Repositori analisis norma standar prosedur kriteria dan SOP pelayanan administrasi.

---

## 3. Protokol Ramah Konteks: Dua Mode Kognitif Agent

Untuk mencegah fenomena *Context Bloat* dan *Attention Dilution* (beban 150+ tools di jendela obrolan), The Factory membagi peran agent ke dalam 2 mode:

```
┌────────────────────────────────────────────────────────────────────────┐
│                        DUA MODE KERJA AGENT                           │
├────────────────────────────────────────────────────────────────────────┤
│ MODE 1: THE BUILDER / FACTORY MODE (Saat Memproduksi Proyek)           │
│ • Bekerja di: Root Hub (`/home/aseps/MCP`)                            │
│ • Muatan Konteks: Profil "Builder" (Scaffolding, Systemd, Port, Evals) │
│ • Output: Melahirkan direktori `workspace/<project>/` + `PROJECT.md`  │
├────────────────────────────────────────────────────────────────────────┤
│ MODE 2: THE RESIDENT / MAINTAINER (Saat Mengembangkan Proyek Jadi)    │
│ • Bekerja di: `workspace/<project>/`                                  │
│ • Muatan Konteks: HANYA membaca `PROJECT.md` milik proyek tersebut     │
│ • Seluruh beban mesin pabrik Layer 0 s.d. Layer 4 DILEPAS DARI PROMPT  │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Mekanisme "Off-Prompt Scaffolding" (Smart, Efisien, Token-Friendly)

Alih-alih menyuruh LLM menulis 30 file kode dasar proyek (yang menghabiskan 40.000 token):
1. **Pabrik Menyediakan Cetakan di Disk**: `templates/archetypes/` (misal: `react-dashboard-vite/`, `fastapi-service/`).
2. **Satu Perintah Eksekutif**: Agent cukup menjalankan:
   ```bash
   python3 scripts/ops/scaffold_project.py --name nama-projek --archetype dashboard-react
   ```
3. **Plumbing Otomatis Tanpa Beban Token**:
   - Menyalin template di disk.
   - Mengalokasikan port bebas berikutnya di `config/port-registry.json`.
   - Membuat symlink `workspace/<project>/storage -> ../../storage`.
   - Menghasilkan file kontrak kelahiran `PROJECT.md`.
   - Biaya ke jendela prompt: **$\le 300$ token!**

---

## 5. Kontrak Kelahiran Proyek: Standar `PROJECT.md`

Setiap proyek di `workspace/` wajib memiliki file `PROJECT.md` di root-nya:

```markdown
# PROJECT: [Nama Proyek]
- **Tipe Proyek**  : Dashboard / Web Service / Bot / Pipeline
- **Arketipe**     : dashboard-react-vite
- **Port Jaringan**: [Port terdaftar di config/port-registry.json]
- **Daemon Systemd**: mcp-project-[nama].service
- **Shared Primitives**:
  - Storage : ./storage -> ../../storage
  - MCP Scope: mcp-office, mcp-core (hanya tools yang relevan)
- **Quality Gate**: `npm run build` && `python3 -m pytest`
```

> **Catatan kondisi aktual (26 November 2026):** template di atas menyatakan `Storage : ./storage -> ../../storage`,
> tetapi beberapa proyek yang lebih dulu ada memakai **direktori `storage/` nyata** di dalam proyek
> (`ghs-keuangan`, `korespondensi-server`, `DASHTU-SUPD-II`, `SIP-DADES-BAKEUDA`). Keduanya sah:
> kepemilikan data mengikuti proyek dan dicatat pada `PROJECT.md`; registri storage hub tidak mencakup
> path `workspace/` (lihat [dokumen 25 §4.1](./25-kepemilikan-dan-siklus-hidup-data.md)).

---

## 6. Roadmap Penerapan The Factory

| Fase | Target Milestone | Deskripsi |
|---|---|---|
| **Fase F1** | Katalog Cetakan (`templates/archetypes/`) | Menyediakan cetakan standar Vite+React 19 Tailwind dan FastAPI Python. |
| **Fase F2** | Skrip Scaffolder (`scripts/ops/scaffold_project.py`) | Mengautomasi alokasi port, symlink storage, dan pembuatan `PROJECT.md`. |
| **Fase F3** | Backfill `PROJECT.md` di Proyek Eksisting | Menerbitkan `PROJECT.md` pada 15 proyek aktif di `workspace/`. |
| **Fase F4** | Dynamic Scoped MCP Profiles | Menyediakan konfigurasi profile MCP client berdasarkan direktori proyek. |
