# 🌌 MCP Unified Hub

> **The Universal Intelligence Orchestrator**
> Infrastruktur AI Agent terpusat yang mengintegrasikan Memori Jangka Panjang (LTM), Knowledge Base PUU, Otomatisasi Alur Kerja, dan Layanan MCP dalam satu ekosistem monorepo.

---

## 🏗️ Arsitektur Hub & Submodule

```
mcp-universal-agent-system (hub)
├── servers/                 → 11 server MCP modular; stack MCP kanonik
├── apps/                    → aplikasi produk terpisah (gdrive-index, scheduler, bot, satria-bot)
├── shared/                  → pustaka bersama yang dipakai server dan layanan
├── core/                    → submodule mcp-core-unified; bukan daemon MCP :8000
├── deployments/             → submodule mcp-service-connectors
├── services/                → layanan inti & konektor (ai-orchestrator, whatsapp-bot-ai, satria-mcp, librechat, OCR, dll.)
├── config/                  → manifest dan konfigurasi; modular-servers.json otoritatif
├── scripts/                 → runner, setup, dan operasi
├── archive/                 → arsip kode non-aktif terkelola (manifest fail-closed)
├── docs/                    → dokumentasi proyek & catatan migrasi (docs/migration/)
├── public/                  → kanal publik (materi "keluar" / deployable)
├── tasks/                   → task control center
└── .mcp.json                → konfigurasi MCP stdio untuk IDE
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
| **Modular Server Suite** | `servers/` | ✅ **AKTIF — Stack MCP Kanonik** | 11 domain server; IDE menggunakan stdio melalui `servers.stdio_runner` dan `.mcp.json`. HTTP persisten dipakai selektif sesuai konsumen terdaftar; Office, ULA, dan Legal juga menyediakan SSE. |
| **Monolithic MCP Unified** | `core/mcp-unified/` (kode dihapus) | ⛔ **RETIRED — 25 Nov 2026** | Bukan runtime aktif. Port `:8000` berstatus deprecated; unit `mcp-unified.service` inactive/disabled. Rincian penutupan ada di catatan migrasi historis dan manifest operasional. |
| **Legacy Modular MCP** | checkout opsional `services/modular-mcp/` | ⛔ **DEPRECATED** | Bukan stack aktif dan tidak menjadi sumber konfigurasi. Gunakan `servers/`. |

Aturan:
- **Jangan** menambah fitur MCP pada stack **LEGACY/DEPRECATED** — fitur server baru masuk ke `servers/`.
- `config/modular-servers.json` adalah sumber otoritatif identitas server, port, dependensi, dan mode operasi; jangan menyimpulkan bahwa semua server harus selalu aktif.
- Profil operasi: **stdio untuk IDE/on-demand; HTTP persisten hanya untuk konsumen service-to-service yang terdaftar**. Office, ULA, dan Legal juga menyediakan SSE.
- Port `:8000` dan monolit `core/mcp-unified` telah dipensiunkan (TASK-314, 25 November 2026). Jangan menghidupkan kembali layanan tersebut atau mengalokasikan ulang portnya.
- `core/` tetap merupakan submodule terpisah; penghapusan monolit MCP bukan berarti seluruh submodule `core/` dihapus.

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

📖 **Aturan Kanonik**: [.agents/AGENTS.md](.agents/AGENTS.md)
🔧 **Penegakan (hooks/gates/stack kanonik)**: [docs/02-architecture/20-agentic-enforcement-hardening.md](docs/02-architecture/20-agentic-enforcement-hardening.md)

---

## 🗂️ Indeks Produk Hukum GDrive (MAF/MCP)

Pipeline sinkronisasi indeks peraturan/kebijakan dari Google Drive ke
`workspace/Gdrive-sync/dokumentasi-produk-hukum-kebijakan/README.md`.

- **Generator**: `apps/gdrive-index/build_index_readme.py` — ekstraksi PyMuPDF, fallback RunPod OCR untuk scan, validasi nomor/judul, render blok indeks idempoten.
- **Runner MCP/MAF**: `apps/gdrive-index/run_gdrive_index.py` (wrapper kompatibilitas transisi dipertahankan di `scripts/run_gdrive_index.py`).
- **Profil MAF**: `gdrive-index` (`core/agent_framework/mcp_registry.py`) via `MAFCodeAgent(profile="gdrive-index")` atau `bidirectional_server.py --agent gdrive`.
- **Skill**: `.commandcode/skills/gdrive-index/SKILL.md` (mirror `.agents/skills/gdrive-index` & `.github/skills/gdrive-index`).

```bash
python3 apps/gdrive-index/run_gdrive_index.py --year 2026 --dry-run
python3 apps/gdrive-index/run_gdrive_index.py --year 2026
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

Seluruh panduan teknis, arsitektur, dan SOP tersedia di folder **[`docs/`](./docs/README.md)** (dokumentasi konsolidasi & uji telemetri di [`docs/migration/`](./docs/migration/README.md)).

### Layanan dan Batas Runtime
- **Modular MCP Suite** (`servers/`) — 11 server domain yang menjadi stack MCP kanonik. Detail port, dependensi, dan mode operasi mengikuti [`config/modular-servers.json`](config/modular-servers.json).
- **Aplikasi Mandiri** (`apps/`) — `gdrive-index` (indeks produk hukum GDrive), `scheduler` (`mcp-scheduler`), `bot` (klien Telegram), dan `satria-bot` (webhook kognitif `:8105` & access API `:8106`).
- **Layanan & Konektor** (`services/`) — `ai-orchestrator` (`:8001`), `whatsapp-bot-ai` (`:3001`), `satria-mcp` (`:8107`), `librechat`, `doctr-worker`, `colab-bridge`, dan `xlsx-gdrive-workflow`. Layanan ini bukan pengganti suite MCP kanonik.
- **Konfigurasi IDE** (`.mcp.json`) — menghubungkan server modular via stdio; konektor tambahan yang terdaftar tetap mengikuti konfigurasi masing-masing.
- **Submodule** (`core/`, `deployments/`) — dikelola sebagai repositori terpisah; retirement `core/mcp-unified` tidak menghapus submodule `core/`.
- **Arsip & Legacy** (`archive/`) — arsip kode non-aktif (`archive/src/`, `archive/fastmcp_spike/`, `archive/telegram-bot-legacy/`); checkout opsional `services/modular-mcp/`, jika ada secara lokal, berstatus deprecated dan tidak digunakan sebagai konfigurasi aktif.

---

*Terakhir diperbarui: 2026-12-16*
