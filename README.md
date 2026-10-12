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
bash scripts/mcp_health_check.sh
```

---

## 🛡️ Aturan Operasional Agent

Setiap AI Agent yang bekerja di repositori ini **WAJIB** mengikuti:
1. **Blackbox Protocol**: Memahami, merencanakan, mengeksekusi, dan memvalidasi secara bertahap.
2. **Workspace Hygiene**: Tidak meninggalkan residu di root. Simpan file di folder yang sesuai.
3. **Namespace Isolation**: Selalu gunakan parameter `namespace` dalam setiap operasi memori.

📖 **Detail Lengkap**: [docs/00-meta/02-agent-operational-rules.md](docs/00-meta/02-agent-operational-rules.md)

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
- **MCP Unified** (`core/mcp-unified/`) — Monolithic FastAPI server, WhatsApp bot listener, scheduler daemon (background communicate)
- **Modular MCP Suite** (`services/modular-mcp/`) — Local-first SQLite + sqlite-vec (768-dim) servers (core, memory, knowledge, skills) used natively by Cursor, VSCode, and Agentic IDE
- **Agent Skills (ECC)** (`.agents/skills/`) — Integrated 12 ECC patterns (web apps, testing, sec)

---

*Versi: 3.0 | Terakhir Diperbarui: 2026-08-10 (TASK-119 Integrasi Modular MCP Suite)*
