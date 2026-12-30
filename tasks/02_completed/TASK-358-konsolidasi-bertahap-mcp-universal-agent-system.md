# TASK-358: Konsolidasi Bertahap MCP Universal Agent System (PRD v3.1)

**Dibuat:** 2026-12-15
**Status:** COMPLETED (2026-12-30 — Fase 0, 1, 2 [No-Go], 3 [Pertahankan 12 Server Modular], & 4.1–4.3 Selesai)
**Priority:** HIGH
**Assignee:** Antigravity Agent / aseps
**Klasifikasi Perubahan:** Perubahan Arsitektur & Lifecycle Bertahap ([`docs/02-architecture/28-tata-kelola-perubahan-arsitektur-mcp.md`](../../docs/02-architecture/28-tata-kelola-perubahan-arsitektur-mcp.md) §5)
**Terkait:** TASK-310 (Modular v4.4), TASK-314 (pensiun `core/mcp-unified`), TASK-345/347/349 (kontrak & CI), TASK-350 (`pr-gate` & `pii-check`), TASK-355 (MAF v1.19.0 & fleet 11/11), [`docs/09-proposals/PRD v3.1 Konsolidasi Bertahap MCP Universal Agent System.md`](../../docs/09-proposals/PRD%20v3.1%20Konsolidasi%20Bertahap%20MCP%20Universal%20Agent%20System.md)

---

## 1. Latar Belakang, Tujuan, dan Non-Tujuan

Dokumen [`PRD v3.1 Konsolidasi Bertahap MCP Universal Agent System.md`](../../docs/09-proposals/PRD%20v3.1%20Konsolidasi%20Bertahap%20MCP%20Universal%20Agent%20System.md) menggantikan PRD v2.2 dengan pendekatan inkremental berbasis bukti empiris di atas fondasi `servers/` dan `config/modular-servers.json`.

**Tujuan Utama:**
1. Menyelaraskan dokumentasi arsitektur dengan implementasi kode aktual (MAF 1.19 vs LangGraph historis).
2. Membekukan kontrak perilaku tool MCP (skema JSON + *golden call* read-only) sebelum perubahan struktural.
3. Mengumpulkan bukti telemetri pemanggilan tool (observasi minimal 2 minggu) sebagai dasar konsolidasi server.
4. Mengevaluasi FastMCP melalui *spike* terisolasi pada `mcp-document-server` dengan gerbang keputusan *go/no-go* manusia.
5. Memisahkan kode aplikasi bisnis ke `apps/` tanpa mengubah alokasi port maupun perilaku produksi.
6. Memusatkan kode legacy non-aktif ke `archive/` (tracked) melalui mekanisme *fail-closed* berbasis manifest.

**Non-Tujuan:**
- Menulis ulang logika bisnis, migrasi LTM/KB, membangun coding agent atau CI/CD baru, mengganti MAF, mengeksplorasi Criogen/MMG, atau memindahkan/mengarsipkan `services/ai-orchestrator/`.

---

## 2. Temuan Audit Pra-Eksekusi Terverifikasi (2026-12-15)

Audit *read-only* terhadap repositori (`HEAD: 57b1a529`) sebelum perubahan berkas menghasilkan 7 temuan faktual yang melengkapi dan mengoreksi asumsi awal PRD v3.1:

| ID | Komponen / Area | Temuan Faktual Terverifikasi | Dampak pada Rencana Eksekusi |
|---|---|---|---|
| **T1** | Pohon kerja `main` & `config/modular-servers.json` | Working tree `/home/aseps/MCP` saat ini memuat **28 berkas modified + 9 untracked** dari pekerjaan paralel Srikandi & ULA archive. Di `HEAD` (`57b1a529`), jumlah tool 11 server sesuai PRD (`19/12/5/7/2/17/6/5/26/9/12`), tetapi di working tree `ula.expected_tools` berubah `9` → `15` (+4 modul di `servers/ula/tools/`). | Sesuai Invariant #8 (dilarang menimpa perubahan sesi lain), eksekusi Fase 0 wajib memakai `git worktree` bersih dari `HEAD` atau menunggu commit pekerjaan Srikandi/ULA agar baseline skema `ula` tidak ambigu. |
| **T2** | `vendor/impeccable/` (`20 MB`) | PRD Fase 1 mencantumkan `vendor/impeccable/` sebagai kandidat `archive/`. Hasil `git grep` membuktikan `vendor/impeccable/bin/impeccable` (biner ELF v4.0.0) **masih aktif direferensikan** oleh `.agents/skills/laporan-rapat-harness/SKILL.md:164`, `.commandcode/skills/frontend-design/SKILL.md:65`, dan mirror `.github/skills/`. | **Koreksi Fase 1:** `vendor/impeccable/` **tidak boleh** dipindahkan ke `archive/` karena masih memiliki konsumen aktif dan berukuran `20 MB` biner (berisiko membengkakkan riwayat git). Catat di `docs/migration/FINDINGS.md`. |
| **T3** | Kandidat pembersihan lain (`core/mcp-unified`, `services/modular-mcp`, `src/`, `scratch/`) | `core/mcp-unified/` dan `services/modular-mcp/` **sudah dihapus** dari disk. `src/` (`12 KB`) hanya berisi `__init__.py` kosong (`0 byte`) + `__pycache__`. `scratch/` (`72 KB`) berisi 17 berkas skrip/log uji lama. | Fase 1 berfokus pada pemindahan `src/` via manifest *dry-run* (setelah verifikasi nol impor) dan relokasi `scratch/` → `workspace/scratch/` (gitignored). |
| **T4** | `skills/registry/` (`16 KB`) — Jawaban Pertanyaan Terbuka PRD §11 | Direferensikan langsung oleh stack MCP kanonik: `servers/skills/tools/database.py:30` (`SKILLS_REGISTRY_DIR`), `servers/skills/tools/skill_load_registry.py:25`, serta `.agents/skills/frontend-dev/SKILL.md:5` (berisi `frontend-dev.yaml`, `mikrotik-ops.yaml`, `notulensi-moderator.yaml`). | **Terjawab:** `skills/registry/` **bukan** eksklusif milik Satria Bot dan **tidak boleh** ikut dipindahkan ke `apps/satria-bot/` pada Fase 4. |
| **T5** | Topologi & Kopling Satria (`3001`, `8105`, `8107`) — Jawaban Pertanyaan Terbuka PRD §11 | PRD menyebut Baileys `:3001`, webhook `:8105`, dan facade `:8107` berada di `workspace/satria-bot/`. Faktanya: `:3001` (`whatsapp-bot-ai`, Node.js Baileys) berada di `services/whatsapp-bot-ai/` dan `:8107` (`satria-mcp`) berada di `services/satria-mcp/`. `workspace/satria-bot/` (`2.1 MB`, Python FastAPI) adalah `satria-cognitive-webhook` (`:8105`, unit `infrastructure/systemd/satria-cognitive-webhook.service`, diuji `Makefile:119`). Kopling ke `ai-orchestrator` (`:8001`) **murni HTTP** (`SATRIA_UPSTREAM_URL`), **nol impor Python ke `ai-orchestrator`**, tetapi ada **3 impor ke hub/submodule**: `servers.memory.namespace.BOT_SATRIA` (`src/memory_manager.py:28`, `src/handlers/ocr_handler.py:31`) dan `core.secrets.load_runtime_secrets` (`scripts/ingest_seed_data.py:30`). | **Terjawab:** Tidak ada impor langsung ke `ai-orchestrator`, namun pemindahan `workspace/satria-bot/` → `apps/satria-bot/` pada Fase 4.3 wajib menjaga `PYTHONPATH` root repo, memperbarui `Makefile:119` & unit systemd, serta menentukan secara eksplisit di `docs/migration/ROOT.md` apakah `services/whatsapp-bot-ai/` dan `services/satria-mcp/` tetap di `services/` atau ikut dikonsolidasikan. |
| **T6** | Dokumentasi `LangGraph` vs `MAF` | `README.md` root (pembaruan `2026-12-10`) sudah akurat (MAF & `core/mcp-unified` RETIRED). Referensi `LangGraph` yang masih tersisa berada di `services/whatsapp-bot-ai/README.md:6` serta dokumen arsitektur lama `docs/02-architecture/05-ide-langgraph-agent.md` dan `docs/02-architecture/17-lineage-modular-mcp-vs-kimi.md`. | Fase 0.1 memperbaiki `services/whatsapp-bot-ai/README.md` dan memberi penanda *historis/superseded* pada dokumen arsitektur lama (tanpa menghapus sejarah keputusan sesuai `28-tata-kelola-perubahan-arsitektur-mcp.md` §5). |
| **T7** | Kesiapan DB Kontrak, Backup, Pengaman Hook, & Port Aktif | `storage/admin_data/memory_v2.db` tersedia (`28 MB`, server `memory` aktif di tes kontrak). Skrip `backup_mcp_knowledge.py`, `verify_pg_restore.py`, dan `prune_storage_backups.py` tersedia. Seluruh 11 port MCP (`:8002`–`:8010`, `:8017`–`:8019`) serta `:3001`, `:8001`, `:8105`–`:8109` aktif `LISTEN`. `.commandcode/hooks/guard_shell.py` sudah menolak `sudo`, `git reset --hard`, `git push --force`, dan *opaque heredoc*, tetapi belum memblokir penghapusan path terproteksi workspace di luar manifest. | Fase 0.2–0.4 dapat langsung dieksekusi tanpa hambatan dependensi eksternal; `guard_shell.py` diperkuat untuk path terproteksi (`.git`, `.venv`, `storage/admin_data`, `ltm_snapshots`). |

---

## 3. Rencana Eksekusi Bertahap (Sub-Fase `<300` Baris Diff)

Mengikuti aturan [`.agents/rules/micro_precision_engineering.md`](../../.agents/rules/micro_precision_engineering.md) §4, setiap fase dipecah ke dalam sub-fase bernomor yang terisolasi per modul logis.

### Fase 0 — Baseline dan Bukti (Target: 1–2 Minggu)

- **Fase 0.1 — Kerangka Dokumen Migrasi & Rekonsiliasi Dokumentasi**
  - Buat `docs/migration/README.md` (aturan migrasi: 1 server/PR, larangan ubah port/manifest tanpa persetujuan, urutan gate) dan tautkan satu baris dari `.agents/AGENTS.md` tanpa duplikasi aturan.
  - Inisialisasi `docs/migration/FINDINGS.md` (format standar `FINDING-<n>`, langsung memuat temuan awal T2/T4/T5) dan draf `docs/migration/ROOT.md`.
  - Rekonsiliasi referensi `LangGraph` pada `services/whatsapp-bot-ai/README.md` serta banner status historis pada `docs/02-architecture/05-ide-langgraph-agent.md` dan `17-lineage-modular-mcp-vs-kimi.md`.
- **Fase 0.2 — Rekam Baseline Gate & Backup Terverifikasi**
  - Jalankan `make gate` dan `make contract-check`; rekam output, status per suite, dan durasi eksekusi ke `storage/reports/migration_phase0_baseline_<tanggal>.md`.
  - Simpan snapshot baseline `.mcp.json` dan `config/modular-servers.json` ke `storage/backups/migration_phase0/`, buat git tag baseline pada commit bersih.
  - Jalankan `scripts/maintenance/backup_mcp_knowledge.py` diikuti `scripts/maintenance/verify_pg_restore.py` (restore ke klaster sementara) dan simpan bukti verifikasinya di `storage/reports/`.
- **Fase 0.3 — Pembekuan Skema Kontrak 11 Server & Golden Call Read-Only**
  - Perluas `servers/tests/test_contract_stdio_matrix.py` untuk menulis/membandingkan `name`, `description`, dan `inputSchema` seluruh tool ke `servers/tests/baselines/<id>.json` untuk ke-11 server.
  - Tambahkan tes *golden call* read-only berbasis fixture lokal sementara (tanpa jaringan dan tanpa kredensial) dimulai dari server `document` (target *spike* Fase 2) dan tool read-only `core`.
- **Fase 0.4 — Hardening Pengaman Agent & Target `make migrate-gate`**
  - Perkuat `.commandcode/hooks/guard_shell.py` agar menolak `rm -rf` pada path terproteksi workspace (`.git`, `.venv`, `storage/admin_data`, `ltm_snapshots`, serta direktori kode di luar prosedur manifest) dan tambahkan unit test di `tests/test_hooks_config.py` / `scripts/ops/test_hooks.sh`.
  - Dokumentasikan pengaman setara untuk eksekusi via Antigravity di `docs/migration/README.md`.
  - Tambahkan target `make migrate-gate` di `Makefile` yang menjalankan: `lint`, `typecheck`, `contract-check`, `pytest servers/tests/test_modular_manifest.py`, `docs-drift-check`, `pii-check`, dan `hooks-check`.
- **Fase 0.5 — Aktivasi Telemetri Log Pemanggilan Tool**
  - Pasang/verifikasi pencatatan log pemanggilan tool terstruktur (nama server, nama tool, timestamp, transport, status sukses/error, durasi; argumen disanitasi dengan `scrub_sensitive_data`) pada layer eksekusi bersama (`servers/`) ke `logs/` atau `storage/` tanpa membocorkan PII/secret.
  - Mulai jendela observasi minimal **2 minggu** sebagai syarat masuk Fase 3.
- **Fase 0.6 — Inventaris Dependensi Lengkap (`docs/migration/DEPENDENCIES.md`)**
  - Susun peta impor statis (AST/`git grep`) dan konsumen runtime (`ss -tlnp`, unit systemd, cron, Makefile, skill) untuk: `workspace/satria-bot/`, `services/ai-orchestrator/` (termasuk `submodules/satria/` & `maf_workflow.py`), `scripts/run_gdrive_index.py`, `skills/registry/`, `vendor/`, `src/`, `scratch/`, serta konsumen SSE (`office`, `ula`, `legal`).
  - Audit lokasi sesi/kredensial WhatsApp (`storage/whatsapp/`), aturan `.gitignore`, dan invarian masking PII pada Satria Bot.
- **Fase 0.7 — Gerbang Penutupan Fase 0**
  - Verifikasi seluruh gerbang Fase 0 hijau: `make migrate-gate`, `make gate`, baseline 11 server terkunci, log pemanggilan aktif, bukti restore `mcp_knowledge` tercatat, serta `DEPENDENCIES.md`, `ROOT.md`, dan `FINDINGS.md` selesai direview pemilik.

---

### Fase 1 — Pembersihan Aman (Target: 1 Minggu, Setelah Fase 0 Disetujui)

- **Fase 1.1 — Relokasi `scratch/` & Pembersihan Berbasis Manifest**
  - Pindahkan `scratch/` (`72 KB`) ke `workspace/scratch/` (pastikan tercakup `.gitignore`).
  - Bangun/jalankan skrip arsip *fail-closed* berbasis manifest (pola `scripts/ops/prune_storage_backups.py`: *dry-run* default, abort bila daftar proteksi kosong) hanya untuk path yang terbukti **0 referensi** di Fase 0.6 (mis. `src/`; **`vendor/impeccable/` dikecualikan** sesuai Temuan T2).
- **Fase 1.2 — Audit Ukuran, PII, Secret, & Gerbang Fase 1**
  - Sebelum commit ke `archive/`: verifikasi `du -sh archive/`, `make pii-check`, `make secret-scan`, dan perbarui `config/port-registry.json` hanya bila ada entri terdampak.
  - **Gerbang:** `make gate`, `bash scripts/ops/mcp_health_check.sh`, dan `git grep` path lama menghasilkan 0 referensi aktif.

---

### Fase 2 — Spike FastMCP pada `mcp-document-server` (Target: 2 Minggu, Keputusan Go/No-Go)

- **Fase 2.1 — Lingkungan Staging Terisolasi**
  - Siapkan `.venv.staging` terpisah (**dilarang** menyentuh `/home/aseps/MCP/.venv` aktif) dan alokasi port uji sementara yang didaftarkan di `config/port-registry.json` bila diperlukan uji HTTP.
- **Fase 2.2 — Re-implementasi Spike & Uji Paritas Keamanan**
  - Implementasikan spike FastMCP untuk `mcp-document-server` (2 tool) di dalam `servers/` (branch/worktree terisolasi).
  - Uji paritas wajib: kesetaraan skema & *golden call* (`contract-check`), paritas `capability_guard`, `scrub_sensitive_data`, `install_http_hardening`, kompatibilitas stdio + HTTP, serta audit kompatibilitas versi FastMCP vs MCP SDK.
- **Fase 2.3 — Laporan Evaluasi & Gerbang Keputusan Manusia (Go/No-Go)**
  - Dokumentasikan metrik upaya migrasi, risiko keamanan, dan pemeliharaan di `docs/migration/FINDINGS.md`.
  - **STOP untuk keputusan pemilik:**
    - **Go:** Lanjutkan migrasi bertahap 1 server per PR sesuai urutan risiko naik (`skills` → `knowledge` → `ula` → `legal` → `office` → `bridge` → `memory` → `core`).
    - **No-Go:** Pertahankan registry custom `servers.base`; catat keputusan arsitektur resmi dan bersihkan artefak staging.

---

### Fase 3 — Konsolidasi Server Berbasis Bukti (Target: 2 Minggu, Syarat: Log Fase 0 ≥ 2 Minggu)

- **Fase 3.1 — Analisis Bukti Telemetri & Konsumen SSE**
  - Evaluasi log pemanggilan ≥2 minggu dan koneksi `ss -tlnp`/log akses untuk mengecek kriteria penggabungan `document` → `office`, status pemakaian `decision` & `orchestrator`, audit per-tool `bridge`, konsumen CORS `legal`, serta konsumen SSE `office` dan `ula`.
  - Ajukan proposal perubahan manifest ke pemilik (**persetujuan manusia wajib** sebelum mengubah `config/modular-servers.json` atau `.mcp.json`).
- **Fase 3.2 — Eksekusi Manifest, Unit Systemd, & Verifikasi Kontrak**
  - Terapkan perubahan yang disetujui pada `config/modular-servers.json` dan `config/port-registry.json`, jalankan `python3 scripts/ops/generate_systemd_units.py`, regenerasi `docs/generated/mcp-stack.md` bila berlaku, lalu verifikasi `pytest servers/tests/test_modular_manifest.py`, `make contract-check`, `make docs-drift-check`, dan `bash scripts/ops/mcp_health_check.sh`.

---

### Fase 4 — Pemisahan `apps/` (Target: 2–3 Minggu, 1 PR per Langkah, Urutan Risiko Naik)

- **Fase 4.1 — `apps/gdrive-index/`**
  - Pindahkan `scripts/run_gdrive_index.py` dan `build_index_readme.py` ke `apps/gdrive-index/` dengan mempertahankan *wrapper* kompatibilitas di `scripts/` selama masa transisi.
  - Perbarui allowlist `scripts/`, profil `gdrive-index` di `core/agent_framework/mcp_registry.py` (mengikuti tata kelola submodule `core/` pada `28-tata-kelola-perubahan-arsitektur-mcp.md` §4.3), dan skill `.commandcode`/`.agents/skills/gdrive-index`.
  - **Verifikasi:** Run nyata GDrive index menghasilkan `README.md` yang identik dengan baseline Fase 0.
- **Fase 4.2 — `apps/bot/` dan `apps/scheduler/`** *(Audit selesai 2026-12-15; siap dieksekusi setelah `FINDING-11` & `FINDING-12` disetujui)*
  - **4.2a (`apps/scheduler/` dari `services/task-scheduler/`, 1 PR):**
    1. Audit & verifikasi baseline tes (`pytest services/task-scheduler/tests -q`: `4 passed`).
    2. Pindahkan kode ke `apps/scheduler/` (`git mv`), pertahankan `scheduler -> .`, perbarui `infrastructure/systemd/mcp-scheduler.service`, `enable_scheduler.sh`, `Makefile` (`LINT_SRCS` / test path bila relevan), serta `apps/scheduler/README.md` (termasuk prosedur rollback).
    3. Selama masa cutover unit sistem `/etc/systemd/system/mcp-scheduler.service` (`root:root`), sediakan jalur transisi aman atau instruksi persis untuk pemilik (`sudo cp infrastructure/systemd/mcp-scheduler.service /etc/systemd/system/mcp-scheduler.service && sudo systemctl daemon-reload && sudo systemctl restart mcp-scheduler`), lalu verifikasi PID aktif berjalan dari `apps/scheduler/daemon.py` dan `pytest apps/scheduler/tests -q` lulus.
  - **4.2b (`apps/bot/` dari `services/telegram-bot/`, 1 PR):**
    1. Tindak lanjuti keputusan pemilik pada `FINDING-11` (**Opsi A** pindahkan & perbaiki paket/tes penuh vs **Opsi B** pindahkan klien aktif `main.py` ke `apps/bot/` dan arsipkan artefak legacy `integrations.telegram` + `*.pid.stale-*` ke `archive/telegram-bot-legacy/` via `archive_paths.py`).
    2. Perbarui dokumentasi `README.md`, periksa `pii-check` & `secret-scan`, dan tambahkan uji unit/fungsional sintetis jalur `platform="telegram"` (`apps/bot/main.py` ↔ `ai-orchestrator` `/api/v1/chat` mock & `editMessageText`).
- **Fase 4.3 — `apps/satria-bot/` (Urutan Paling Akhir, Jendela Pemeliharaan & Persetujuan Manusia Wajib)** *(Audit selesai 2026-12-15; siap dieksekusi setelah persetujuan `FINDING-13` & `FINDING-14`)*
  1. **Pra-cutover:** Buat git tag `pre-migration-phase4-3-20261215` dan verifikasi baseline sehat `:3001`, `:8105`, `:8106`, `:8107`, `:8001` serta `pytest workspace/satria-bot/scripts -q` (`71 passed`).
  2. **Pemindahan & Referensi Repo:** Pindahkan `workspace/satria-bot/` (`:8105` `satria-cognitive-webhook` + `:8106` `access_app.py`) → `apps/satria-bot/` (`git mv`). **`services/ai-orchestrator/submodules/satria/` tidak dipindah**; **`skills/registry/` tidak dipindah** (`FINDING-4`); **`services/whatsapp-bot-ai/` (`auth_info*`) tidak disentuh**.
  3. **Audit PII/Secret & Pembaruan Lintas-Berkas:** Perbarui 16 key path di `config/pii-baseline.json` tanpa menambah PII (`FINDING-13`), pastikan `.gitignore` tetap melindungi cache/log/env lokal, perbarui `Makefile:120`, `config/port-registry.json`, `config/knowledge-namespaces.json`, `servers/tests/security/test_ocr_pdf_hardening.py`, `tests/test_requirements_ci_coverage.py`, skill `laporan-rapat-harness` (`send_whatsapp.py`) & `notulensi-moderator` (+ sync Copilot), serta `infrastructure/systemd/satria-cognitive-webhook.service` & template `evaluasi-uu23-access*.service` (tanpa mengubah port `3001`, `8105`, `8106`, `8107`, `8001`).
  4. **Cutover Systemd (`:8106` user + `:8105` root):** Agen me-reload `~/.config/systemd/user/evaluasi-uu23-access*.service` (`:8106`, tanpa `sudo`); pemilik mengeksekusi cutover `/etc/systemd/system/satria-cognitive-webhook.service` (`:8105`) dengan `sudo` (menjaga drop-in `20-ula-discovery.conf`).
  5. **Gerbang:** `make gate`; health check `:3001`, `:8105`, `:8106`, `:8107`, `:8001`; `pytest apps/satria-bot/scripts -q` (invarian masking PDP); serta **uji fungsional sintetis** jalur Satria, Hasanah, dan Telegram dibanding baseline Fase 0.

---

## 4. Tata Kelola & Batas Otonomi (HITL)

| Kategori Aksi | Kebijakan Eksekusi |
|---|---|
| **Boleh dieksekusi setelah rencana fase disetujui** | Penulisan dokumen `docs/migration/`, penambahan tes kontrak/golden call, penambahan `make migrate-gate`, penguatan `guard_shell.py`, pencatatan log tool ter-scrub, pemindahan `archive/` via manifest *dry-run* yang lolos `pii-check` & `0 referensi`. |
| **Wajib konfirmasi eksplisit manusia per aksi** | Perubahan `.mcp.json`; modifikasi/penghapusan server di `config/modular-servers.json`; perubahan `config/global/*` (`sync_global_agent_config.py`); keputusan Go/No-Go FastMCP (akhir Fase 2); pemindahan Satria Bot (Fase 4.3); modifikasi submodule `core/`/`deployments/`; eksekusi item `FINDINGS.md` di luar scope; operasi `git push`/penghapusan permanen. |
| **Dilarang keras (Invariant)** | Menjalankan `sudo`, `git reset --hard`, `git push --force`, menimpa perubahan sesi lain di working tree kotor, memakai namespace memori `default`, atau memindahkan `services/ai-orchestrator/`. |

---

## 5. Acceptance Criteria

- [x] **AC-0 (Fase 0):** `make gate` & `make migrate-gate` hijau; baseline JSON skema tool ke-11 server tersimpan di `servers/tests/baselines/` + *golden call* read-only lulus; log pemanggilan tool aktif (`logs/mcp-tool-calls.jsonl`); backup `mcp_knowledge` + `verify_pg_restore.py` terbukti lulus (`120` tabel dipulihkan); `docs/migration/{README,DEPENDENCIES,ROOT,FINDINGS}.md` selesai disusun (menunggu review keputusan pemilik atas `FINDING-2`..`FINDING-6`).
- [x] **AC-1 (Fase 1):** Path non-referensi berpindah via manifest *fail-closed* tanpa biner besar/PII/secret; `scratch/` pindah ke `workspace/scratch/`; `make gate` & `mcp_health_check.sh` hijau; rujukan mati lama ditertibkan (`FINDING-7`..`FINDING-9` ditutup).
- [x] **AC-2 (Fase 2):** Spike FastMCP `mcp-document-server` teruji `6/6 passed` terhadap kontrak `baselines/document.json`, `capability_guard`, `scrub_sensitive_data`, dan HTTP hardening; keputusan **`No-Go`** disetujui pemilik di `FINDING-10` dan kode spike diarsipkan ke `archive/fastmcp_spike/`.
- [x] **AC-3 (Fase 3):** Keputusan konsolidasi didasarkan pada log ≥2 minggu (`logs/mcp-tool-calls.jsonl`, 2026-12-15..2026-12-30: 999 calls, seluruh 12 server aktif dipakai) & cutover `mcp-rust-hub` (PRD 41 Gelombang 1–2) → keputusan **pertahankan 12 server modular** tanpa penggabungan manifest (`test_modular_manifest.py`, `make contract-check`, `mcp_health_check.sh` hijau).
- [x] **AC-4 (Fase 4):** `apps/` terbentuk tanpa perubahan port (`3001`, `8001`, `8105`, `8107`, `8002`–`8019`), bebas kebocoran PII/secret, run nyata GDrive index identik baseline, uji fungsional sintetis Satria/Hasanah/Telegram lulus, cutover `:8105` (PID `2132499`) & `:8106` (PID `2126753`) aktif dari `apps/satria-bot/`, dan tidak ada entri `Status: open` tersisa di `FINDINGS.md`.

---

## 6. Subtasks

- [x] `358-PRE`: Audit *read-only* pra-eksekusi terhadap PRD v3.1 & pencatatan temuan T1–T7 di `TASK-358`.
- [x] `358-0A`: Kerangka `docs/migration/{README,FINDINGS,ROOT}.md` & rekonsiliasi referensi `LangGraph` vs `MAF` (Fase 0.1).
- [x] `358-0B`: Rekam baseline `make gate` + `make contract-check`, snapshot config, git tag `pre-migration-prd-v3.1-phase0-20261215`, serta `backup_mcp_knowledge.py` + `verify_pg_restore.py` (`120` tabel OK) (Fase 0.2).
- [x] `358-0C`: Pembekuan `servers/tests/baselines/<id>.json` (11 server) & *golden call* read-only `document` + `core` (Fase 0.3).
- [x] `358-0D`: Hardening `guard_shell.py` & penambahan target `make migrate-gate` (Fase 0.4).
- [x] `358-0E`: Aktivasi telemetri pemanggilan tool ter-scrub (`logs/mcp-tool-calls.jsonl`) pada 11 server modular (Fase 0.5).
- [x] `358-0F`: Penyusunan `docs/migration/DEPENDENCIES.md` & audit kopling/PII Satria Bot + konsumen SSE (Fase 0.6–0.7).
- [x] `358-1A`: Relokasi `scratch/` → `workspace/scratch/` & `src/` → `archive/src/` via `scripts/ops/archive_paths.py` (manifest *fail-closed*, dry-run default); `vendor/impeccable/` & `skills/registry/` dikecualikan (Fase 1).
- [x] `358-2A`: Spike FastMCP `mcp-document-server` (`servers/document/fastmcp_spike.py` + `test_fastmcp_document_spike.py`) di `.venv.staging` (`:8027`) + evaluasi Go/No-Go di `FINDING-10` (menunggu keputusan pemilik) (Fase 2).
- [x] `358-3A`: Evaluasi log ≥2 minggu (2026-12-15..2026-12-30, 999 calls) selesai → seluruh 12 server memiliki trafik riil & 11/12 sudah di `mcp-rust-hub`, sehingga konsolidasi manifest tidak diperlukan (pertahankan 12 server modular) (Fase 3).
- [x] `358-4A`: Pemisahan `apps/gdrive-index/` (`build_index_readme.py` + `run_gdrive_index.py`, wrapper transisi `scripts/run_gdrive_index.py`, allowlist `gdrive_index_refresh`, mirror skill) + verifikasi paritas SHA-256 output `README.md` nyata (Fase 4.1).
- [x] `358-4B`: Pemisahan `apps/scheduler/` (`git mv` langsung tanpa symlink transisi; unit `infrastructure/systemd/mcp-scheduler.service` diperbarui, menunggu cutover `sudo` pemilik sesuai `FINDING-12`) dan `apps/bot/` (`FINDING-11` Opsi B: klien aktif `apps/bot/main.py` + 3 unit test offline, sisa legacy diarsipkan ke `archive/telegram-bot-legacy/`) (Fase 4.2).
- [x] `358-4C`: Pemisahan `apps/satria-bot/` via `git mv`, relokasi 16 key `config/pii-baseline.json` (`FINDING-13`), pembaruan skill `laporan-rapat-harness`/`notulensi-moderator` + mirror Copilot, pembaruan referensi/tes/unit systemd, restart unit user `:8106` (`evaluasi-uu23-access`), & uji fungsional sintetis Satria/Hasanah/Telegram (Fase 4.3) — *unit root `:8105` siap cutover `sudo` oleh pemilik sesuai `FINDING-14`*.

---

## 7. Risiko, Mitigasi, dan Rollback

| Risiko | Dampak | Mitigasi & Rollback |
|---|---|---|
| Konflik dengan perubahan Srikandi/ULA yang belum di-commit di pohon kerja utama | Tinggi | Jangan menyentuh modifikasi sesi lain; gunakan `git worktree` bersih untuk tes atau tunggu commit ULA sebelum mengunci `baselines/ula.json`. |
| Guard keamanan (`capability_guard`, `scrub_sensitive_data`, HTTP hardening) tergerus saat spike FastMCP | Tinggi | Uji paritas keamanan wajib di Fase 2.2; otomatis *No-Go* bila tidak 100% setara. |
| Pembengkakan repo & patahnya skill aktif jika `vendor/impeccable/` (20 MB) dipindah ke `archive/` | Tinggi | `vendor/impeccable/` dikecualikan dari `archive/` berdasarkan Temuan T2. |
| Kebocoran PII/sesi WhatsApp saat `workspace/satria-bot/` masuk folder tracked `apps/` | Tinggi | Audit `.gitignore`, `make pii-check`, `make secret-scan` sebelum `git add` pertama; `storage/whatsapp/` tidak dipindah; rollback instan ke git tag pra-Fase 4.3. |
| Perubahan pada submodule `core/` (`mcp_registry.py` di Fase 4.1) menyebabkan drift gitlink | Sedang | Ikuti alur perubahan lintas-repo `28-tata-kelola-perubahan-arsitektur-mcp.md` §4.3 (commit di repo pemilik lalu pin gitlink di hub). |

---

## 8. Keputusan Pra-Eksekusi untuk Mulai Fase 0

1. **Isolasi Pohon Kerja (T1):** Eksekusi Fase 0 dilakukan menggunakan `git worktree` terpisah dari `HEAD` (`57b1a529`, baseline `ula=9` sesuai PRD) agar tidak mengganggu 28 berkas modified di working tree utama, **atau** menyelesaikan/commit pekerjaan Srikandi/ULA terlebih dahulu agar baseline langsung mengunci `ula=15`.
2. **Persetujuan Koreksi Audit (T2, T4, T5):** Mengadopsi pengecualian `vendor/impeccable/` dari Fase 1, mempertahankan `skills/registry/` di root untuk `servers/skills`, dan memperjelas batas `workspace/satria-bot/` (`:8105`) vs `services/whatsapp-bot-ai/` (`:3001`) & `services/satria-mcp/` (`:8107`) di `docs/migration/ROOT.md`.
