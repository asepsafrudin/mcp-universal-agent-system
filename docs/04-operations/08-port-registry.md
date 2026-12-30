# 08-port-registry — Protokol Alokasi & Port Registry

> **Status**: Aktif sejak 2026-08-07
> **Owner**: 🤖 Antigravity Agent
> **Kategori**: 04 — Operations
> **Lokasi terkait**: [`config/port-registry.json`](../../config/port-registry.json), [`docs/04-operations/05-persistent-service.md`](05-persistent-service.md)

Dokumen ini menjelaskan **Protokol Port Registry** yang wajib dipatuhi oleh seluruh developer dan AI Agent untuk mengelola, mendaftarkan, dan memakai port di dalam ekosistem MCP Unified guna menghindari konflik alokasi port.

---

## 1. Latar Belakang

Meningkatnya jumlah service, bot, server database, dan agent IDE yang berjalan di lingkungan WSL lokal dapat menimbulkan konflik jika agent atau developer membuka port baru secara sembarangan. Untuk itu, port harus dikelola secara terpusat melalui file [`config/port-registry.json`](../../config/port-registry.json).

---

## 2. Peta Port Terdaftar (Port Mapping)

Layanan inti dan port yang dialokasikan saat ini adalah sebagai berikut:

| Port | Protokol | Service | Owner | Path / Lokasi | Deskripsi |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **22** | TCP | `ssh` | `root` | System | Akses Secure Shell |
| **53** | TCP/UDP | `dnsmasq` | `root` | System | DNS Lokal |
| **3001** | TCP | `whatsapp-bot-ai` | `aseps` | [`services/whatsapp-bot-ai/`](../../services/whatsapp-bot-ai/) | WhatsApp Bot AI (Node.js) |
| **3002** | TCP | `reserved-system` | `root` | System | Port Utility System |
| **3005** | TCP | `korespondensi-frontend` | `aseps` | [`workspace/korespondensi-server/frontend/`](../../workspace/korespondensi-server/frontend/) | Frontend Web UI Korespondensi (Vite) |
| **5432** | TCP | `postgresql-main` | `root` | System (Docker: `mcp-pg`) | Database Utama |
| **5433** | TCP | `postgresql-secondary` | `postgres` | System | Database Lokal Sekunder |
| **6379** | TCP | `redis` | `root` | System (Docker: `mcp-redis`) | Cache & Message Broker — publish **loopback-only** `127.0.0.1:6379` (bind `0.0.0.0` hanya di dalam container), AUTH aktif, AOF `yes` |
| **8000** | TCP | `mcp-unified-sse` | `aseps` | *(retired)* [`core/mcp-unified/mcp_server_sse.py`](../../core/mcp-unified/mcp_server_sse.py) | Server daemon SSE utama — **RETIRED** (monolit dihapus, TASK-314) |
| **8001** | TCP | `mcp-ai-orchestrator` | `aseps` | [`services/ai-orchestrator/`](../../services/ai-orchestrator/) | Unified AI Orchestrator (FastAPI, MAF) untuk bot WhatsApp/Telegram |
| **8022** | TCP | `antigravity-ssh` | `aseps` | [`/home/aseps/MCP`](../../) | Akses remote SSH Antigravity |
| **8082** | TCP | `korespondensi-server` | `aseps` | [`workspace/korespondensi-server/`](../../workspace/korespondensi-server/) | Server Manajemen Surat |
| **8085** | TCP | `evaluasi-uu23-serve` | `aseps` | [`workspace/evaluasi-uu23-2014/serve/`](../../workspace/evaluasi-uu23-2014/serve/) | Kanal baca statis read-only Evaluasi UU 23 2014 |
| **8086** | TCP | `evaluasi-uu23-public` | `aseps` | [`workspace/evaluasi-uu23-2014/serve/`](../../workspace/evaluasi-uu23-2014/serve/) | Kanal baca publik sementara (`UU23_SERVE_MODE=public`); `/internal` & `/review/` tidak tersedia |
| **8106** | TCP | `evaluasi-uu23-access` | `aseps` | [`apps/satria-bot/src/access_app.py`](../../apps/satria-bot/src/access_app.py) | Access API TASK-273 (OTP/handoff/sesi); bind loopback, hanya untuk app evaluasi |
| **8090** | TCP | `doctr-ocr-server` | `aseps` | [`/home/aseps/doctr-env/`](/home/aseps/doctr-env/) | **RETIRED 2026-12-29** (PRD 41 Fase 0 / TASK-364) — `doctr-ocr.service` di-disable; OCR lokal memakai Rust `ocr-worker` on-demand (`oar-ocr`) |
| **8091** | TCP | `reserved-system` | `root` | System | Port utility OCR root |
| **11434** | TCP | `ollama` | `ollama` | System | Engine Model LLM Lokal |

### Dynamic Allocation Range (44000 - 46000)
Port di rentang **44000-46000** dicadangkan secara khusus untuk alokasi internal dinamis (seperti VS Code/Antigravity Language Servers, debugger, dan proxy internal).

---

## 3. Protokol & SOP Agen (Port Allocation Protocol)

Setiap kali AI Agent atau developer berniat untuk menjalankan/mengonfigurasi sebuah layanan web server atau API port baru, **WAJIB** mengikuti prosedur berikut:

### Langkah 1: Periksa Port Registry
- Baca file [`config/port-registry.json`](../../config/port-registry.json) untuk melihat apakah layanan atau path yang bersangkutan sudah memiliki port yang terdaftar.
- **Wajib gunakan port yang sudah ada** jika layanan tersebut sudah terdaftar. Dilarang keras membuka port acak atau baru untuk service/path yang sama.

### Langkah 2: Pilih Port Baru jika Belum Terdaftar
- Jika layanan benar-benar baru, cari port yang belum terpakai di rentang user-service (**8000 - 8999**).
- Jalankan pemeriksaan jaringan (tanpa `-p` untuk menghindari hang):
  ```bash
  ss -tuln | grep :<port_target>
  ```
  Pastikan perintah tersebut tidak mengembalikan output apa pun (port kosong).

### Langkah 3: Daftarkan ke Port Registry
- Update file [`config/port-registry.json`](../../config/port-registry.json) dengan menambahkan entri baru. Contoh entri:
  ```json
  {
    "port": 8083,
    "protocol": "tcp",
    "service": "nama-service-baru",
    "owner": "aseps",
    "path": "/home/aseps/MCP/path/ke/service",
    "description": "Fungsi singkat service"
  }
  ```
- Lakukan commit perubahan tersebut pada repositori git.

### Langkah 4: Jalankan Service
- Jalankan service pada port yang baru saja dialokasikan dan didaftarkan.

---

*Last Updated: 2026-08-11*
