# Inventaris Dependensi, Konsumen Transport, & Batas Kopling — PRD v3.1 (`TASK-358`)

**Tanggal Verifikasi:** 2026-12-15 WIB
**Metode:** Analisis impor statis (`git grep` / inspeksi modul), audit konfigurasi layanan (`librechat.yaml`, `.mcp.json`, `Makefile`, unit systemd), dan pemeriksaan port aktif (`ss -tlnp`, `make status`).

---

## 1. Inventaris Target Direktori & Modul (Fase 1 & Fase 4)

| Target | Ukuran & Status Git | Siapa Mengimpor / Memanggil Target | Apa yang Diimpor Target | Kesimpulan & Tindakan Migrasi |
|---|---|---|---|---|
| `workspace/satria-bot/` | `2,1 MB`, **tracked** di hub (`!workspace/satria-bot/` pada `.gitignore:24`) | `Makefile:119` (`pytest workspace/satria-bot/scripts -q`); unit systemd `infrastructure/systemd/satria-cognitive-webhook.service` (port `:8105`); reverse proxy Baileys `:3001` → `:8105/webhook/wa`. | **0 impor Python ke `services/ai-orchestrator/`** (murni HTTP proxy ke `SATRIA_UPSTREAM_URL` `:8001/api/v1/chat`). Mengimpor 2 modul hub/submodule: `servers.memory.namespace.BOT_SATRIA` (`src/memory_manager.py:28`, `src/handlers/ocr_handler.py:31`) dan `core.secrets.load_runtime_secrets` (`scripts/ingest_seed_data.py:30`). | Pindah ke `apps/satria-bot/` pada **Fase 4.3** (urutan terakhir, jendela pemeliharaan). Wajib pertahankan `PYTHONPATH` root repo, perbarui `Makefile:119` & unit systemd, serta jalankan `pii-check` + `secret-scan`. |
| `services/ai-orchestrator/` & `submodules/satria/` | `238 MB`, tracked di hub (bukan git submodule; `.gitmodules` hanya memuat `core` dan `deployments`) | Upstream HTTP `:8001/api/v1/*` bagi `whatsapp-bot-ai` (`:3001`), `satria-cognitive-webhook` (`:8105`), dan `services/telegram-bot`; dipantau `scripts/mcp_health_monitor.py` & diuji `Makefile:121`. | `submodules/satria/maf_workflow.py` mengimpor langsung dari root `services/ai-orchestrator/`: `mcp_tools`, `rbac`, `token_callback`, `shared.{llm_provider,maf_harness,text_utils,tool_adapter}`, dan **`submodules.hasanah.prompts`** (`build_ghs_rules_injection`). | **Tidak dipindah dan tidak diarsipkan** (Keputusan #5 & #6 PRD v3.1). Memisahkan `submodules/satria/` akan memutus impor internal dan memengaruhi `hasanah`. |
| `scripts/run_gdrive_index.py` & `build_index_readme.py` | Tracked di hub | `servers/core/tools/gdrive_index.py:83` (`root / "scripts" / "run_gdrive_index.py"`), `servers/tests/test_gdrive_index_tool.py:16`, `servers/tests/test_gdrive_direct_update.py:62`, `tests/test_gdrive_index_readme.py:7`, `.commandcode/skills/gdrive-index/SKILL.md` (dan mirror `.github/skills/`), serta `README.md:92-102`. Catatan: `core/agent_framework/mcp_registry.py:150-166` memanggil nama tool MCP `gdrive_index_refresh` & `gdrive_tree_refresh`, **bukan** path berkas langsung. | `run_gdrive_index.py` membungkus `workspace/Gdrive-sync/dokumentasi-produk-hukum-kebijakan/build_index_readme.py`; memakai PyMuPDF (`fitz`), `shared/gdrive_ops.py`, dan fallback OCR. | Pindah ke `apps/gdrive-index/` pada **Fase 4.1** dengan mempertahankan *wrapper* kompatibilitas di `scripts/run_gdrive_index.py`, memperbarui `servers/core/tools/gdrive_index.py` + tes + skill, dan memverifikasi run nyata menghasilkan `README.md` identik baseline. |
| `skills/registry/` | `16 KB`, tracked di hub (`frontend-dev.yaml`, `mikrotik-ops.yaml`, `notulensi-moderator.yaml`) | **`servers/skills/tools/database.py:30`** (`SKILLS_REGISTRY_DIR = f"{REPO_ROOT_STR}/skills/registry"`), **`servers/skills/tools/skill_load_registry.py:25`**, `.agents/skills/frontend-dev/SKILL.md:5` (+ mirror `.github/skills/`), dan `docs/00-meta/08-agent-skill-authoring.md:39`. | Definisi YAML pasif (tanpa kode Python). | **Pertahankan di root repo (`FINDING-4`).** Terbukti dipakai oleh stack MCP kanonik `mcp-skills-server`, bukan eksklusif Satria Bot. |
| `vendor/impeccable/` | `20 MB` (biner ELF statis v4.0.0), tracked di hub | `.agents/skills/laporan-rapat-harness/SKILL.md:164`, `.agents/skills/laporan-rapat-harness/references/html-brief.md:75`, `.commandcode/skills/frontend-design/SKILL.md:65` (+ `references/anti-patterns.md:35`), dan seluruh mirror `.github/skills/`. | Biner mandiri `vendor/impeccable/bin/impeccable` + `CHECKSUM.sha256`. | **Dikecualikan dari `archive/` Fase 1 (`FINDING-2`).** Masih aktif dipakai 2 skill produksi dan berupa biner `20 MB`. |
| `src/` | `12 KB` (`src/__init__.py` 0 byte + `__pycache__`), tracked di hub | Tidak ada impor dari `servers/`, `shared/`, maupun `tests/`. Terdapat 4 skrip ETL lawas di `scripts/` (`scripts/cleanup_duplicates.py:10`, `scripts/etl/process_gdrive_to_vision.py:18-19`, `scripts/extract_arsip_puu.py:27`, `scripts/process_arsip_to_vision.py:30`) yang menulis `from src.database / src.ollama_service` (modul milik proyek korespondensi lawas yang tidak pernah ada di `src/` root). | Kosong (`0 byte`). | **Kandidat valid Fase 1 (`archive/` atau pembersihan via manifest + *dry-run*)**, karena `src/` root hanya cangkang `__init__.py` kosong. |
| `scratch/` | `72 KB` (17 skrip/log eksperimen lama), gitignored (`.gitignore:194`) | 0 referensi di seluruh kode produksi, server MCP, maupun suite tes. | Skrip ad-hoc lokal Juni–Desember 2026. | **Relokasi aman pada Fase 1** ke `workspace/scratch/` (tetap gitignored). |

---

## 2. Inventaris Konsumen Server MCP, HTTP, & SSE (Dasar Fase 3)

Seluruh 11 server MCP modular aktif (`11/11 healthy, 11/11 ready` pada `2026-12-15`):

| Server (`id`) | Port | Mode Operasi | Konsumen Stdio Terdaftar | Konsumen HTTP / SSE Terdaftar (Terverifikasi Kode) | Implikasi Awal untuk Fase 3 |
|---|---:|---|---|---|---|
| `core` | `8002` | systemd + stdio | `.mcp.json`, `MAFCodeAgent` (`mcp_registry.py`) | Probe health monitor (`scripts/mcp_health_monitor.py`) | Dipertahankan; amati log tool `logs/mcp-tool-calls.jsonl` selama ≥2 minggu. |
| `memory` | `8004` | runner + stdio | `.mcp.json`, `MAFCodeAgent` | Probe health + klien ber-token `MEMORY_MCP_TOKEN` | Dipertahankan (`memory_v2.db` aktif `28 MB`). |
| `knowledge` | `8005` | runner + stdio | `.mcp.json` | Probe health | Dipertahankan; amati log 2 minggu. |
| `skills` | `8006` | runner + stdio | `.mcp.json` | Probe health | Dipertahankan; bergantung pada `skills/registry/`. |
| `document` | `8007` | runner + stdio | `.mcp.json`, profil `gdrive-index` (`mcp_registry.py:164`) | Probe health | Target *spike* FastMCP (Fase 2); kandidat gabung ke `office` di Fase 3 bila log 2 minggu menunjukkan pemanggil sama. |
| `bridge` | `8008` | runner + stdio | `.mcp.json` | Probe health | Evaluasi per-tool setelah ≥2 minggu log `mcp-tool-calls.jsonl`. |
| `decision` | `8009` | runner + stdio | `.mcp.json` | **`services/satria-mcp/src/config.py:40`** (`jev_url = http://127.0.0.1:8009`, `upstream_bridge.py:205`) | **Memiliki konsumen terdaftar (`satria-mcp`)**; tidak boleh diarsipkan tanpa memutus/memigrasikan fallback `jev_url` terlebih dahulu dan membuktikan 0 panggilan selama ≥2 minggu. |
| `orchestrator` | `8010` | runner + stdio | `.mcp.json` | **`services/satria-mcp/src/config.py:41`** (`maf_url = http://127.0.0.1:8010`, `catalog.py:113`) | **Memiliki referensi konfigurasi terdaftar di `satria-mcp`** (`depends_on: ["decision"]`); wajib evaluasi log 2 minggu + konfirmasi dampak `satria-mcp` sebelum pengarsipan. |
| `office` | `8017` | systemd + stdio + **SSE** | `.mcp.json` | **`services/librechat/librechat.yaml:47,155`** (`http://127.0.0.1:8017/sse`, `OFFICE_MCP_TOKEN`) | **SSE Office memiliki konsumen aktif (`LibreChat`) — SSE tidak boleh dihapus.** |
| `ula` | `8018` | runner + stdio + **SSE** | `.mcp.json` | **`services/librechat/librechat.yaml:48,169`** (`http://127.0.0.1:8018/sse`, `ULA_MCP_TOKEN`, CORS `:3080` & `satria.supd2.net`) | **SSE ULA memiliki konsumen aktif (`LibreChat`) — SSE tidak boleh dihapus.** |
| `legal` | `8019` | runner + stdio + **SSE** | `.mcp.json`, profil `satria_kantor` (`mcp_registry.py:169`) | **`services/satria-mcp/src/config.py:39` & `upstream_bridge.py:148-149`** (`http://127.0.0.1:8019/sse` + REST fallback, CORS terdaftar) | **Dipertahankan beserta endpoint SSE/HTTP-nya** sesuai PRD §5 Fase 3. |

---

## 3. Audit Khusus Satria Bot, Sesi WhatsApp, & Invarian PII/PDP

1. **Pemisahan 3 Layanan Satria di Disk:**
   - **Gateway WhatsApp Baileys (`:3001`):** `services/whatsapp-bot-ai/` (Node.js, sub-repositori git mandiri `ahead 22`, di-gitignore oleh hub pada `.gitignore:166`).
   - **Cognitive Webhook & Omnichannel Router (`:8105`):** `workspace/satria-bot/` (Python FastAPI, unit `infrastructure/systemd/satria-cognitive-webhook.service`, sudah di-track git oleh hub melalui `!workspace/satria-bot/`).
   - **MCP SSE Facade (`:8107`):** `services/satria-mcp/` (Python FastAPI + `RobustSseServerTransport`, unit `satria-mcp.service`, tracked di hub).
2. **Verifikasi Batas Kopling ke `services/ai-orchestrator/` (`:8001`):**
   - `workspace/satria-bot/` memanggil `ai-orchestrator` semata-mata melalui HTTP (`SATRIA_UPSTREAM_URL`, default `http://127.0.0.1:8001/api/v1/chat`, autentikasi header `X-Webhook-Secret`).
   - Terbukti **tidak ada impor langsung** (`0` kecocokan `from services.ai_orchestrator` / `import submodules`) dari `workspace/satria-bot/` ke kode `ai-orchestrator`.
3. **Lokasi Sesi/Kredensial WhatsApp & Perlindungan PII:**
   - Direktori `storage/whatsapp/` tidak digunakan saat ini; berkas sesi autentikasi Baileys (`auth_info`, `auth_info_backup_*`, `auth_info_staging`) berada di dalam `services/whatsapp-bot-ai/` yang sudah terisolasi dari indeks git hub (`.gitignore:166`).
   - Di dalam `workspace/satria-bot/`, artefak cache lokal (`.pytest_cache`, `.ruff_cache`, `*.db`, `*.log`, `.env*`) tercakup aturan global `.gitignore`. Sebelum pemindahan ke `apps/satria-bot/` pada Fase 4.3, eksekusi `make pii-check` dan `make secret-scan` wajib lulus dengan `0` temuan baru serta tes unit PDP (`pytest apps/satria-bot/scripts -q`) wajib hijau.

---

## 4. Audit Pra-Pemindahan Fase 4.2 (`apps/scheduler/` & `apps/bot/`)

Verifikasi `read-only` pada `2026-12-15`:

| Target | Ukuran & Git | Status Runtime & Unit Systemd | Ketergantungan Internal / Impor | Status Suite Tes Saat Ini | Temuan & Persyaratan Migrasi |
|---|---|---|---|---|---|
| `services/task-scheduler/` → `apps/scheduler/` | `548 KB` (`20` berkas tracked, termasuk symlink `scheduler -> .`) | **AKTIF** (`PID 1601` sejak 12 Des, unit sistem `/etc/systemd/system/mcp-scheduler.service` milik `root:root`, `ProtectHome=read-only`). | `config.py:15` memakai `Path(__file__).resolve().parents[2]` (`MCP_ROOT`, tetap valid di `apps/scheduler/`). Koneksi ke PostgreSQL `:5433` + Redis `:6379`. `api.py`, `daemon.py`, `database.py`, `redis_queue.py` memiliki fallback import `from core.config import settings`; skrip setup lama (`enable_legal_agent_scheduler.sh`, `legal_agent_implementation.sh`, dan sebagian template) merujuk path retired `mcp-unified/...`. | `pytest services/task-scheduler/tests -q`: **4 passed (`0,14s`)**. | Memerlukan pembaruan unit systemd `infrastructure/systemd/mcp-scheduler.service` dan cutover `/etc/systemd/system/mcp-scheduler.service` via `sudo` oleh pemilik (`FINDING-12`), serta pembersihan/pelestarian symlink `scheduler -> .` dan fallback `services/task-scheduler` selama transisi. |
| `services/telegram-bot/` → `apps/bot/` | `1,9 MB` (tracked; termasuk 3 file residu `*.pid.stale-*` & `mcp-telegram-bot.service` lawas) | **TIDAK AKTIF** (`0` proses, `0` unit systemd aktif; `infrastructure/systemd/README.md:53` mencatat `mcp-telegram-bot.service` berstatus `inactive / disabled`). | Terdiri atas 2 generasi dalam 1 direktori: (1) `main.py` (`65` baris, *dumb client* HTTP ke `ai-orchestrator` `:8001/api/v1/chat`), dan (2) modul bot monolitik lama pindahan `core/mcp-unified/integrations/telegram/` yang masih mengimpor `from integrations.telegram import ...` (`__init__.py:28`, `run.py:18`) yang tidak ada di `sys.path`. `shared/config.py:63` & `services/ai-orchestrator/main.py:408` mendukung `platform="telegram"`. | `pytest services/telegram-bot/tests`: **GAGAL collection** (`3 errors` dari root / `5 errors` dengan `PYTHONPATH=services` akibat `ModuleNotFoundError: No module named 'integrations'`). | Wajib keputusan pemilik atas `FINDING-11`: memindahkan seluruh direktori + memperbaiki *packaging*/tes (`Opsi A`), atau memisahkan `main.py` aktif ke `apps/bot/` dan mengarsipkan artefak legacy `integrations.telegram` yang rusak (`Opsi B`). |

*(Status 2026-12-15: Fase 4.2a & 4.2b selesai; `mcp-scheduler.service` aktif di `/home/aseps/MCP/apps/scheduler/daemon.py` `PID 1705278`; `apps/bot/main.py` teruji 3/3 dan sisa legacy `services/telegram-bot` diarsipkan ke `archive/telegram-bot-legacy/`.)*

---

## 5. Audit Pra-Pemindahan & Matriks Cutover Fase 4.3 (`workspace/satria-bot/` → `apps/satria-bot/`)

Verifikasi `read-only` pada `2026-12-15 16:38 WIB`:

1. **Komposisi & Kedalaman Direktori (`64` berkas tracked, `2,1 MB`, `71 passed` di `pytest workspace/satria-bot/scripts -q`):**
   - `workspace/satria-bot` dan `apps/satria-bot` memiliki kedalaman relatif identik terhadap `MCP_ROOT` (kedalaman 2), sehingga seluruh resolusi `parents[3]` (`src/_bootstrap_path.py`, `src/sandbox_executor.py`) dan `parents[4]` (`src/access/config.py`, `src/routers/common.py`) tetap valid di `apps/satria-bot/`.
2. **Dua Layanan Aktif yang Dipasok Langsung oleh `workspace/satria-bot/`:**
   - **`:8105` (`satria-cognitive-webhook`, status `ok`, `mode: shadow`):** Unit systemd **sistem** (`/etc/systemd/system/satria-cognitive-webhook.service` milik `root:root` + drop-in `20-ula-discovery.conf`), menunjuk `WorkingDirectory=/home/aseps/MCP/workspace/satria-bot` & `ExecStart=.../workspace/satria-bot/src/main.py`. Cutover wajib memakai `sudo` oleh pemilik (`FINDING-14`).
   - **`:8106` (`evaluasi-uu23-access`, `src/access_app.py`, status `ok`):** Unit systemd **user** (`~/.config/systemd/user/evaluasi-uu23-access.service` & `evaluasi-uu23-access-maintenance.service`), template di `workspace/evaluasi-uu23-2014/deploy/systemd/`, menunjuk `WorkingDirectory=/home/aseps/MCP/workspace/satria-bot/src` & `PYTHONPATH=...`. Dapat direload via `systemctl --user` tanpa `sudo`.
3. **Referensi Lintas-Repositori yang Wajib Diperbarui pada PR Fase 4.3:**
   - `Makefile:120` (`pytest workspace/satria-bot/scripts -q`) & `LINT_SRCS` (opsional / catatan legacy), plus `docs/03-development/03-testing-strategy.md:15`.
   - `infrastructure/systemd/satria-cognitive-webhook.service` + `workspace/evaluasi-uu23-2014/deploy/systemd/evaluasi-uu23-access*.service` + `~/.config/systemd/user/evaluasi-uu23-access*.service`.
   - `.agents/skills/laporan-rapat-harness/scripts/send_whatsapp.py:22` & `.agents/skills/notulensi-moderator/SKILL.md:449,471` (+ mirror `.github/skills/`).
   - `servers/tests/security/test_ocr_pdf_hardening.py:37,58`.
   - `config/port-registry.json:326,350`, `config/knowledge-namespaces.json:182`, `tests/test_requirements_ci_coverage.py:26,104`.
   - `docs/02-architecture/22-platform-ai-satria-librechat-mcp.md:33`, `23-...:119`, `docs/04-operations/08-port-registry.md:38`, dan `.gitignore:24`.
4. **Dampak Gerbang PII (`FINDING-13`):**
   - `config/pii-baseline.json:511-574` mencatat **16 berkas** milik `workspace/satria-bot/` (`12` berkas tes di `scripts/test_*.py` + `4` berkas di `src/`). Memindahkan direktori ke `apps/satria-bot/` akan membuat `make pii-check` gagal (`exit 1`) kecuali 16 key path di `config/pii-baseline.json` direlokasi secara eksplisit (dengan jumlah hitungan PII tidak bertambah) atas persetujuan pemilik.
