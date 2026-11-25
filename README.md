# 🌌 MCP Unified Hub

> **The Universal Intelligence Orchestrator**
> Infrastruktur AI Agent terpusat yang mengintegrasikan Memori Jangka Panjang (LTM), Knowledge Base PUU, Otomatisasi Alur Kerja, dan Layanan MCP dalam satu ekosistem monorepo.

---

## 🏗️ Arsitektur Hub & Submodule

```
mcp-universal-agent-system (hub)
├── core/                    → submodule: mcp-core-unified
│   ├── mcp-unified/         → MCP server, knowledge/RAG, agents, tools
│   └── shared/
├── deployments/             → submodule: mcp-service-connectors
│   └── services/            → Vane, WAHA (arsip), Serena, DB infra
├── services/                → in-hub application services
│   ├── ai-orchestrator/     → LangGraph orchestrator (KB PUU, LTM, contacts)
│   ├── whatsapp-bot-ai/     → Baileys WhatsApp bot + memory
│   ├── telegram-bot/
│   ├── doctr-worker/
│   ├── xlsx-gdrive-workflow/
│   └── modular-mcp/         → modular suite (git-ignored submodule / workspace branch)
├── scripts/                 → ops scripts
├── docs/                    → Source of Truth dokumentasi
├── public/                  → kanal publik (materi "keluar" / deployable)
├── tasks/                   → task control center
└── .gitmodules
```

### Submodules

| Path | Remote Repo |
|------|-------------|
| `core` | [mcp-core-unified](https://github.com/asepsafrudin/mcp-core-unified) |
| `deployments` | [mcp-service-connectors](https://github.com/asepsafrudin/mcp-service-connectors) |

---

## 🧭 Stack Kanonik (Source of Truth)

Stack MCP kanonik dan komponen legacy yang sedang ditransisikan:

| Stack | Path | Status | Peran |
|-------|------|--------|-------|
| **Modular Server Suite** | `servers/` | ✅ **AKTIF — Stack Kanonik Tunggal** | Suite modular lokal-first `:8002–:8019` & stdio runner (`servers.stdio_runner`); server utama untuk seluruh IDE & Agent (`.mcp.json`) |
| **Monolithic MCP Unified** | `core/mcp-unified/` (kode **dihapus**) | ⛔ **RETIRED — 25 Nov 2026** | Tidak kanonik. Port `:8000` ditandai `deprecated` di `config/port-registry.json`; konsumen (`:8000` SSE, launcher stdio legacy, unit turunan) sudah dimigrasikan ke suite modular. Unit `mcp-unified.service` kini `inactive`/`disabled` dan dependency legacy pada unit terpasang sudah dibersihkan (TASK-314 selesai). |
| **Legacy Modular MCP** | `services/modular-mcp/` | ⛔ **DEPRECATED** | Digantikan `servers/`; **tidak aktif** di Cline (`.agents/AGENTS.md` §6) |

Aturan:
- **Jangan** menambah fitur baru di stack **LEGACY/DEPRECATED** — pindahkan/tambahkan di `servers/`.
- `config/modular-servers.json` tetap **otoritatif** untuk port & proses `servers/`.
- Profil operasi yang disepakati: **stdio untuk IDE/on-demand; HTTP persisten hanya untuk konsumen service-to-service yang terdaftar**. Jangan menganggap seluruh 11 server harus selalu hidup sebagai daemon HTTP.
- Port `:8000` sudah **dipensiunkan** (TASK-314, 25 November 2026): monolit `core/mcp-unified` dihapus, registry menandainya `deprecated`, health check melaporkannya sebagai `RETIRED`, dan unit `mcp-unified.service` sudah `inactive`/`disabled`.
- Bila menyentuh README stack di submodule (`core/`) atau subrepo git-ignored (`services/modular-mcp/`), sertakan banner status yang sama.

---

## 🚀 Quick Start

```bash
# Clone hub + submodules
git clone --recurse-submodules https://github.com/asepsafrudin/mcp-universal-agent-system.git
cd mcp-universal-agent-system

# Atau jika sudah clone tanpa --recurse-submodules:
git submodule update --init --recursive

# Verifikasi setup monorepo (TASK-068)
bash scripts/setup_monorepo.sh

# Sinkronisasi seluruh repositori
bash scripts/manage_repos.sh pull

# Cek kesehatan sistem
bash scripts/ops/mcp_health_check.sh
```

---

## 🛡️ Aturan Operasional Agent

Setiap AI Agent yang bekerja di repositori ini **WAJIB** mengikuti:
1. **Blackbox Protocol**: Memahami, merencanakan, mengeksekusi, dan memvalidasi secara bertahap.
2. **Workspace Hygiene**: Tidak meninggalkan residu di root. Simpan file di folder yang sesuai.
3. **Namespace Isolation**: Selalu gunakan parameter `namespace` dalam setiap operasi memori.

📖 **Detail Lengkap**: [docs/00-meta/02-agent-operational-rules.md](docs/00-meta/02-agent-operational-rules.md)
🔧 **Penegakan (hooks/gates/stack kanonik)**: [docs/02-architecture/20-agentic-enforcement-hardening.md](docs/02-architecture/20-agentic-enforcement-hardening.md)

---

## 🗂️ Indeks Produk Hukum GDrive (MAF/MCP)

Pipeline sinkronisasi indeks peraturan/kebijakan dari Google Drive ke
`workspace/Gdrive-sync/dokumentasi-produk-hukum-kebijakan/README.md`.

- **Generator**: `build_index_readme.py` — ekstraksi PyMuPDF, fallback RunPod OCR untuk scan, validasi nomor/judul, render blok indeks idempoten.
- **Wrapper MCP/MAF**: `scripts/run_gdrive_index.py` (wajib; berada di allowlist `scripts/`).
- **Profil MAF**: `gdrive-index` (`core/agent-framework/mcp_registry.py`) via `MAFCodeAgent(profile="gdrive-index")` atau `bidirectional_server.py --agent gdrive`.
- **Skill**: `.commandcode/skills/gdrive-index/SKILL.md` (mirror `.agents/skills/gdrive-index`).

```bash
python3 scripts/run_gdrive_index.py --year 2026 --dry-run
python3 scripts/run_gdrive_index.py --year 2026
```

Via MCP: `script_pipeline_run(script_path="/home/aseps/MCP/scripts/run_gdrive_index.py", args='["--year","2026"]')`.
Baseline 2026: 16 dokumen, 0 `needs_review`, 1 TOR dikecualikan. Verifikasi tree tetap utuh, marker `BEGIN:INDEX`/`END:INDEX` tepat satu pasang, dan laporan di `storage/reports/`.

---

## 🌐 Kanal Publik (Public Surface)

Semua materi yang tampil ke pihak luar ("keluar") berada di satu tempat: **[`public/`](./public/)**.

- **`public/manifest.json`** — sumber kebenaran daftar artefak publik (dashboard, laporan, policy brief, hasil build).
- **`public/index.html`** — registry, dihasilkan otomatis oleh `scripts/publish_public.py`.
- Aturan: setiap artefak publik **wajib** terdaftar di manifest; **tanpa data pribadi**; folder public **di-track git**.

Batas internal vs publik & cara menambah artefak: [`docs/kanal-publik/`](./docs/kanal-publik/README.md) dan [`public/README.md`](./public/README.md).

Regenerate registry:

```bash
python3 scripts/publish_public.py
```

---

## 📚 Dokumentasi Terpusat

Seluruh panduan teknis, arsitektur, dan SOP tersedia di folder **[`docs/`](./docs/README.md)**.

### Services Utama
- **AI Orchestrator** (`services/ai-orchestrator/`) — LangGraph + Groq + KB PUU RAG + ECC Personas
- **WhatsApp Bot** (`services/whatsapp-bot-ai/`) — Baileys + durable/recent memory
- **MCP Unified legacy** (`core/mcp-unified/`) — **RETIRED 25 Nov 2026** (TASK-314): kode dihapus, unit `inactive`/`disabled`, konsumen dimigrasikan ke suite modular.
- **Modular MCP Suite (kanonik)** (`servers/`) — 11 server domain; IDE memakai stdio melalui `.mcp.json`, sedangkan HTTP persisten digunakan selektif sesuai konsumen dan manifest. `services/modular-mcp/` bersifat **legacy/deprecated**.
- **Agent Skills (ECC)** (`.agents/skills/`) — Integrated 12 ECC patterns (web apps, testing, sec)

---

*Versi: 3.0 | Terakhir Diperbarui: 2026-08-10 (TASK-119 Integrasi Modular MCP Suite)*
