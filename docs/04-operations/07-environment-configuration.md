# Environment Configuration Guide

> **Status**: Aktif sejak 2026-07-07
> **Owner**: 🤖 Cline Agent (Cline IDE)
> **Kategori**: 04 — Operations
> **Lokasi terkait**: [`config/env/`](../config/env/), [`scripts/load_env.py`](../scripts/load_env.py), [`.env.example`](../../.env.example)

Dokumen ini menjelaskan **struktur hierarkis environment variables** di MCP Unified, cara load, dan konvensi penamaan. Dibuat sebagai bagian dari konsolidasi `.env` pada 7 Juli 2026.

---

## 1. Latar Belakang

Sebelum 2026-07-07, konfigurasi environment tersebar di **8 file `.env`/`.env.*`** tanpa struktur jelas, dengan variabel yang:
- **Duplikat** antar file (mis. `PG_*` dan `POSTGRES_*` untuk database yang sama).
- **Inkonsisten** dalam penamaan (`TELEGRAM_*` vs `TG_*`, `CLOUDFLARE_*` vs `CF_*`).
- **Tersimpan di lokasi non-standar** (`scratch/.env`, `storage/raw_documents/.env`).
- **Tanpa namespace prefix** untuk modul besar.

Konsolidasi ini menghasilkan **struktur hierarkis per domain** yang dapat di-load otomatis.

---

## 2. Struktur File

```
/home/aseps/MCP/
│
├── .env                              # [DEV-ONLY] Override tipis (legacy, opsional)
├── .env.example                      # [MASTER TEMPLATE] Peta seluruh variabel
├── .env.backup.YYYYMMDD_HHMMSS       # Backup otomatis (auto-generated)
│
├── config/
│   ├── credentials/                  # Secret file spesifik provider (sudah ada)
│   │   ├── google/                   # Service account JSON, OAuth client, token
│   │   └── telegram.env              # Credentials Telegram khusus
│   │
│   └── env/                          # [BARU] Environment files per domain
│       ├── .env.core                 # Core MCP, Postgres, Redis, JWT, Pythonpath
│       ├── .env.ai                   # AI providers: Groq, OpenAI, Gemini, dll
│       ├── .env.workspace            # Google Drive, Workspace, GitHub
│       ├── .env.cloud                # Cloudflare, Supabase
│       ├── .env.messaging            # Telegram, WhatsApp (WAHA)
│       ├── .env.integrations         # Canva, Unsplash, Noun Project, Pexels, SIKERJA
│       ├── .env.openhands            # OpenHands native SDK
│       ├── .env.backup               # [KREDENSIAL BACKUP] role `mcp_backup` (BYPASSRLS) untuk mcp-db-backup — mode 600, gitignored
│
├── scripts/
│   └── load_env.py                   # [BARU] Loader hierarkis otomatis
│
├── services/
│   └── whatsapp-bot-ai/
│       └── .env.example              # Template khusus service ini
│
└── workspace/
    ├── DASHTU-SUPD-II/
    │   └── .env.example              # Template khusus Cloud Run applet
    └── korespondensi-server/
        ├── .env                      # Override lokal (dev)
        └── .env.example              # Template khusus korespondensi-server
```

---

## 3. Domain Breakdown

### 3.1 `.env.core` — Core MCP
- **Loaded by**: Semua modul internal, scheduler, MCP server.
- **Isi utama**:
  - PostgreSQL: `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`
  - Redis: `REDIS_URL`
  - Logging: `MCP_LOG_LEVEL`
  - Security: `MCP_JWT_SECRET`, `MCP_WEBHOOK_SECRET`
  - Self-healing: `MCP_SELF_HEALING_ENABLED`, `MCP_SELF_HEALING_DAILY_TIME`
  - Path: `PYTHONPATH`

### 3.1b `.env.backup` — Kredensial Backup (khusus `mcp-db-backup`)
- **Loaded by**: unit `mcp-db-backup.service` melalui drop-in
  `/etc/systemd/system/mcp-db-backup.service.d/10-backup-role.conf`.
- **Isi utama**: `BACKUP_PG_KNOWLEDGE_USER=mcp_backup` dan
  `BACKUP_PG_KNOWLEDGE_PASSWORD` — role khusus `LOGIN BYPASSRLS` yang dibuat oleh
  [`scripts/ops/apply_backup_rls_fix.sh`](../../scripts/ops/apply_backup_rls_fix.sh).
- **Alasan**: RLS `FORCE` (TASK-334/336) membuat `mcp_user` tidak bisa `pg_dump`.
  `BYPASSRLS` **hanya** diberikan ke `mcp_backup`; `mcp_user` tetap `bypassrls=false`
  agar RLS aplikasi utuh.
- **Aturan**: mode `600`, milik `aseps`, **gitignored** (`.gitignore` → `*.env.backup*`).
  Jangan pernah menaruh kredensial ini di file env lain atau di repo.

### 3.2 `.env.ai` — AI / LLM Providers
- **Loaded by**: AI agents, OCR pipeline, vision tools, `mcp-ai-orchestrator`.
- **Isi utama**:
  - Groq: `GROQ_API_KEY`, `GROQ_MODEL`
  - OpenAI: `OPENAI_API_KEY`, `OPENAI_API_KEY_AGENTIC_SCHEDULER`
  - Google Gemini: `GEMINI_API_KEY`, `GEMINI_MODEL`
  - Anthropic: `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL`
  - Google Cloud Vision: `GOOGLE_VISION_API_KEY`
  - Ollama: `OLLAMA_URL`, `OLLAMA_MODEL`
  - Kimi (Moonshot): `KIMI_API_KEY`
  - OCR LLM: `OCR_USE_LLM`, `OCR_LLM_PROVIDER`, `OCR_LLM_MODEL`
  - HasanahBot: `HASANAH_MENU_ONLY`, `HASANAH_MENU_ONLY_SCOPE` (lihat §3.2b)

### 3.2b HasanahBot menu-only (Japri)
- `HASANAH_MENU_ONLY=1` membuat HasanahBot hanya membalas perintah/menu
  terdaftar di Japri; teks bebas diabaikan **tanpa** memanggil LLM.
- `HASANAH_MENU_ONLY_SCOPE=private` (bawaan) atau `all`. Pada `private`,
  percakapan grup tetap mengikuti `HASANAH_GROUP_LLM_ENABLED`.
- Bukti bayar (media) selalu diizinkan agar alur pembayaran tidak putus.
- Implementasi: `services/ai-orchestrator/submodules/hasanah/menu_policy.py`.
- Pre-filter gateway: `WA_HASANAH_MENU_PREFILTER=1` di `.env.whatsapp-bot`.
  Gateway memanggil `POST /api/v1/hasanah/menu-check` **sebelum** mengirim
  `⏳`; `suppress=true` berarti tidak ada ACK, forward, atau simpan memori.
  Endpoint memakai `is_hasanah_context` + `menu_policy`, sehingga routing
  segmen GHS/SATRIA tetap akurat. Fail-open bila preflight gagal/timeout.
- Rollback: set `HASANAH_MENU_ONLY=0`, lalu restart orchestrator.
- Restart tanpa sudo (unit berjalan sebagai `User=aseps` + `Restart=always`):
  ```bash
  bash scripts/ops/restart_orchestrator_nosudo.sh --timeout 60
  ```
  Skrip memverifikasi kepemilikan proses dan kebijakan `Restart=always`
  sebelum mengirim `SIGTERM`, lalu menunggu `/health` 200. Bila prasyarat
  berubah (mis. unit bukan `User=aseps`), skrip menolak dan menyarankan jalur
  resmi `systemctl`. Migrasi kepemilikan kontrol ke user-systemd/polkit tetap
  memerlukan `sudo` satu kali.

### 3.2c Pilot OTP WhatsApp
- `OTP_WHATSAPP_ENABLED` (`1`/`0`) — saklar OTP WhatsApp.
- `OTP_PILOT_PHONES` — daftar nomor (dipisah koma, dinormalisasi) yang boleh
  meminta OTP saat uji terbatas. Kosong = semua nomor eligible (produksi).
- Gate di `POST /api/auth/request-otp`: saklar → allowlist → kesehatan gateway →
  preflight kuota OTP. Status `THROTTLED` kini jujur (`success=false`), bukan
  diklaim terkirim. Jalur darurat pengurus tetap melewati gate ini.
- `GHS_BACKEND_URL` (env orchestrator, bawaan `http://127.0.0.1:8088`) — URL
  backend GHS untuk dispatcher Hasanah. Di WSL, `127.0.0.1` dapat dialihkan
  policy route ke host; gunakan IP WSL yang stabil, mis.
  `http://10.255.255.254:8088`.

### 3.3 `.env.workspace` — Google Workspace / Drive
- **Loaded by**: korespondensi-server, ETL pipelines, Gmail tools, GDrive tools.
- **Isi utama**:
  - Google Drive: `GDRIVE_FOLDER_ID`, `GDRIVE_TOKEN_PATH`, `GDRIVE_SERVICE_ACCOUNT_FILE`
  - Workspace: `GOOGLE_WORKSPACE_*`
  - GitHub: `GITHUB_PAT`

### 3.4 `.env.cloud` — Cloud Providers
- **Loaded by**: deployment scripts, R2 storage clients, Supabase ETL.
- **Isi utama**:
  - Cloudflare: `CF_ACCOUNT_ID`, `CF_API_TOKEN`, `CF_R2_ENDPOINT`
  - Supabase (Main): `SB_URL`, `SB_KEY`
  - Supabase YOLO: `SB_YOLO_URL`, `SB_YOLO_KEY`, `SB_YOLO_DB_PASSWORD`

### 3.5 `.env.messaging` — Telegram & WhatsApp
- **Loaded by**: Telegram bot, WhatsApp gateway (WAHA), briefing scheduler.
- **Isi utama**:
  - Telegram: `TG_BOT_TOKEN`, `TG_CHAT_ID`, `TG_ADMIN_USERS`, `TG_MODE`
  - WhatsApp: `WAHA_WEBHOOK_PORT`, `WAHA_RECIPIENT`, `WAHA_BRIEFING_GROUP_JID`
  - SRIKANDI archive: `SRIKANDI_USER`, `SRIKANDI_PASS`

### 3.6 `.env.integrations` — Third-Party APIs
- **Loaded by**: graphic-designer agent, image tools, ETL pipelines.
- **Isi utama**:
  - Canva: `CANVA_CLIENT_ID`, `CANVA_CLIENT_SECRET`
  - Unsplash: `UNSPLASH_ACCESS_KEY`, `UNSPLASH_SECRET_KEY`
  - Noun Project: `NOUN_PROJECT_API_KEY`, `NOUN_PROJECT_API_SECRET`
  - Pexels: `PEXEL_API_KEY`
  - SIKERJA (Gov): `SIKERJA_USER`, `SIKERJA_PASSWORD`

### 3.7 `.env.openhands` — OpenHands Native SDK
- **Loaded by**: scheduler (OpenHands jobs), coding delegation tasks.
- **Isi utama**:
  - LLM Backend: `OH_LLM_MODEL`, `OH_LLM_API_KEY`, `OH_LLM_API_BASE`
  - Sandbox: `OH_USE_SANDBOX`, `OH_WORKSPACE`, `OH_TIMEOUT`

---

## 4. Namespace Prefix Convention

Setiap variabel WAJIB menggunakan prefix sesuai domainnya untuk menghindari konflik dan memperjelas ownership:

| Prefix | Domain | Contoh |
|--------|--------|--------|
| `MCP_` | Core MCP | `MCP_LOG_LEVEL`, `MCP_SERVER_URL` |
| `POSTGRES_` | PostgreSQL | `POSTGRES_HOST` |
| `REDIS_` | Redis | `REDIS_URL` |
| `TG_` | Telegram | `TG_BOT_TOKEN` |
| `WAHA_` | WhatsApp Gateway | `WAHA_WEBHOOK_PORT` |
| `WA_` | WhatsApp (legacy) | `WA_RECIPIENT` |
| `HASANAH_` | HasanahBot (GHS) | `HASANAH_MENU_ONLY` |
| `GROQ_` | Groq LLM | `GROQ_API_KEY` |
| `OPENAI_` | OpenAI | `OPENAI_API_KEY` |
| `GEMINI_` | Google Gemini | `GEMINI_API_KEY` |
| `ANTHROPIC_` | Anthropic | `ANTHROPIC_AUTH_TOKEN` |
| `GOOGLE_` | Google Cloud | `GOOGLE_VISION_API_KEY` |
| `GDRIVE_` | Google Drive | `GDRIVE_FOLDER_ID` |
| `CF_` | Cloudflare | `CF_API_TOKEN` |
| `SB_` | Supabase | `SB_URL` |
| `OH_` | OpenHands | `OH_LLM_MODEL` |
| `GITHUB_` | GitHub | `GITHUB_PAT` |
| `OLLAMA_` | Ollama | `OLLAMA_URL` |
| `OCR_` | OCR Pipeline | `OCR_USE_LLM` |
| `SIKERJA_` | SIKERJA Gov | `SIKERJA_USER` |
| `CANVA_` | Canva | `CANVA_CLIENT_ID` |
| `UNSPLASH_` | Unsplash | `UNSPLASH_ACCESS_KEY` |
| `NOUN_PROJECT_` | Noun Project | `NOUN_PROJECT_API_KEY` |
| `PEXEL_` | Pexels | `PEXEL_API_KEY` |

### Legacy Aliases (Backward Compatibility)
File `.env.*` tetap berisi nama lama dengan komentar `# Legacy aliases (backward compat)` agar kode lama tidak langsung rusak. Contoh: `TELEGRAM_BOT_TOKEN` (lama) dan `TG_BOT_TOKEN` (baru) keduanya ada.

**Roadmap deprecation**:
- **2026-08**: Legacy aliases masih didukung, diberi warning log.
- **2026-09**: Legacy aliases di-deprecate, log error.
- **2026-10**: Legacy aliases dihapus dari file env.

---

## 5. Cara Load Environment

### 5.1 Di Python (Recommended)
```python
from scripts.load_env import load_env, check_loaded

# Load semua file di config/env/ + .env root
load_env(verbose=True)

# Verifikasi variabel penting
if not check_loaded():
    raise RuntimeError("Required env vars missing")

# Sekarang aman menggunakan os.getenv
import os
db_host = os.getenv("POSTGRES_HOST")
```

### 5.2 CLI
```bash
# Load + tampilkan semua variabel MCP namespace
python3 scripts/load_env.py --print

# Hanya verifikasi
python3 scripts/load_env.py --check

# Custom direktori
python3 scripts/load_env.py --dir /custom/path

# Skip load dari .env root
python3 scripts/load_env.py --no-root
```

### 5.3 Systemd Service
Edit service file untuk load dari `config/env/`:

```ini
# /etc/systemd/system/mcp-unified.service
[Service]
EnvironmentFile=/home/aseps/MCP/config/env/.env.core
EnvironmentFile=/home/aseps/MCP/config/env/.env.ai
EnvironmentFile=/home/aseps/MCP/config/env/.env.workspace
EnvironmentFile=/home/aseps/MCP/config/env/.env.cloud
EnvironmentFile=/home/aseps/MCP/config/env/.env.messaging
EnvironmentFile=/home/aseps/MCP/config/env/.env.integrations
EnvironmentFile=/home/aseps/MCP/config/env/.env.openhands
```

### 5.4 Docker Compose
```yaml
services:
  mcp-unified:
    env_file:
      - ./config/env/.env.core
      - ./config/env/.env.ai
      - ./config/env/.env.workspace
      - ./config/env/.env.cloud
      - ./config/env/.env.messaging
      - ./config/env/.env.integrations
      - ./config/env/.env.openhands
```

---

## 6. Urutan Prioritas Load

Loader menggunakan **`override=False`**, artinya file yang dimuat **lebih awal** memiliki prioritas **lebih rendah**:

```
[load] config/env/.env.core         ← Prioritas 7 (terendah)
[load] config/env/.env.ai           ← Prioritas 6
[load] config/env/.env.workspace    ← Prioritas 5
[load] config/env/.env.cloud        ← Prioritas 4
[load] config/env/.env.messaging    ← Prioritas 3
[load] config/env/.env.integrations ← Prioritas 2
[load] config/env/.env.openhands    ← Prioritas 1
[load] .env  (root override)        ← Prioritas 0 (tertinggi)
```

**Implikasi**:
- `.env` root men-override apa pun yang di file `config/env/`.
- Cocok untuk dev lokal: developer bisa taruh override spesifik di `.env` tanpa edit file shared.

---

## 7. Best Practices

### DO ✅
- **Selalu gunakan prefix** sesuai domain (lihat Tabel di §4).
- **Rotasi credentials** setiap quarter.
- **Gunakan secret manager** untuk production (Vault, AWS SM, GCP Secret Manager).
- **Jalankan `load_env.py --check`** sebelum deploy.
- **Backup `.env`** sebelum perubahan besar: `cp .env .env.backup.$(date +%Y%m%d)`.

### DON'T ❌
- **JANGAN commit `.env`** (yang berisi nilai asli) ke Git. Hanya `.env.example` yang aman.
- **JANGAN taruh secret di `scratch/`**, `storage/`, atau folder non-standar.
- **JANGAN duplikasi nilai** di beberapa file. Pakai satu sumber kebenaran.
- **JANGAN pakai nama variabel generik** (`HOST`, `PORT`, `API_KEY`) tanpa prefix.

---

## 8. Troubleshooting

### Q: Service gagal start karena variabel tidak ditemukan
**Cek**:
```bash
python3 scripts/load_env.py --check
```
Jika ada variabel yang `MISSING`, tambahkan ke file domain yang sesuai.

### Q: Ada variabel yang di-define di .env tapi tidak ke-load
**Cek urutan prioritas**: `.env` root men-override `config/env/`. Jika variabel di `.env` root kosong/nil, dia akan menang. Solusi: hapus dari `.env` root atau set nilai yang benar.

### Q: Ingin debug variabel yang di-load
**Gunakan**:
```bash
python3 scripts/load_env.py --print | grep POSTGRES
```

### Q: Ingin menambahkan variabel baru
1. Tentukan domain (core, ai, workspace, cloud, messaging, integrations, openhands).
2. Tambahkan ke file `config/env/.env.<domain>` yang sesuai.
3. Sekaligus tambahkan ke `.env.example` (master template) dengan placeholder.
4. Dokumentasikan di §3.

---

## 9. Referensi

- **Loader source**: [`scripts/load_env.py`](../../scripts/load_env.py)
- **Master template**: [`.env.example`](../../.env.example)
- **Operational rules**: [`docs/00-meta/02-agent-operational-rules.md`](../00-meta/02-agent-operational-rules.md)
- **AGENT_RULES**: [`AGENT_RULES.md`](../../AGENT_RULES.md) (Rule #1: Namespace Isolation)

---

## 10. Migration Status (2026-07-07)

Migrasi dependency `.env` root (`/home/aseps/MCP/.env`) ke struktur hierarkis sudah **SELESAI** pada 2026-07-07.

### Hasil Migrasi
- **Baseline**: 62 file dengan referensi `.env` root (53 .py + 6 .service + 3 .sh)
- **Setelah migrasi**: **0 file** dengan referensi aktif
- **Validator**: `python3 scripts/validate_env_migration.py` → exit code 0 ✅
- **Loader**: 7 env file di-load dari `config/env/` (`.env` root sudah di-rename ke `.env.deprecated.20260707`)

### File yang Di-migrasi
- ✅ 6 systemd services (`.service`) — multiple `EnvironmentFile` ke `config/env/.env.*` + legacy fallback `EnvironmentFile=-/home/aseps/MCP/.env`
- ✅ 51 Python scripts (`.py`) — `load_dotenv(...)` → `load_env()` (dari `scripts.load_env`)
- ✅ 3 shell scripts (`.sh`) — `source .env` / `ROOT_ENV=...` → `for f in config/env/.env*; do . "$f"; done`
- ✅ 1 broken service: `mcp-scheduler.service` (referensi ke file tidak ada) di-fix

### Tools
- `scripts/validate_env_migration.py` — Audit dependency
- `scripts/migrate_env_dependencies.py` — Auto-migrator Python scripts
- `scripts/load_env.py` — Loader hierarkis

### Backup
- `storage/backups/systemd-services-2026-07-07/` — Backup 7 service file
- `storage/backups/env-migration-2026-07-07_HHMMSS/` — Backup Python scripts (oleh auto-migrator)
- `.env.backup.20260707_150749` — Backup `.env` sebelum konsolidasi awal
- `.env.deprecated.20260707` — `.env` root lama (untuk rollback)

### Timeline
- **2026-07-07 15:07**: Backup `.env` → `.env.backup.20260707_150749`
- **2026-07-07 15:08-15:09**: Buat 7 file `config/env/.env.*` + script `load_env.py`
- **2026-07-07 15:13**: Update `.env.example` master template (282 baris)
- **2026-07-07 15:30**: Mulai migrasi dependency (Fase 1-6)
- **2026-07-07 15:36**: Migrasi dependency selesai (62 → 0 file)
- **2026-07-07 15:37**: Rename `.env` → `.env.deprecated.20260707`

### Cara Rollback (Darurat)
```bash
# Rollback .env root
sudo mv /home/aseps/MCP/.env.deprecated.20260707 /home/aseps/MCP/.env

# Rollback systemd service (contoh)
sudo cp /home/aseps/MCP/storage/backups/systemd-services-2026-07-07/mcp-unified.service /home/aseps/MCP/core/mcp-unified/
sudo systemctl daemon-reload
sudo systemctl restart mcp-unified
```

---

**Changelog**:
- **2026-07-07** (v1.1): Migrasi dependency selesai. 62 file → 0 referensi aktif. `.env` root di-deprecate.
- **2026-07-07** (v1.0): Initial hierarchical structure. Migrasi dari 8 file `.env` tersebar ke 7 file domain + 1 master template.

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
