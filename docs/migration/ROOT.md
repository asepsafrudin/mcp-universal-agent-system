# Peta Struktur Root Repositori — PRD v3.1 (`TASK-358`)

**Status:** Draf Fase 0 (untuk review pemilik pada penutupan Fase 0)
**Terakhir Diperbarui:** 2026-12-16

Tidak ada target jumlah direktori root yang kaku; setiap perpindahan ke `archive/` atau `apps/` ditentukan oleh bukti referensi di [`DEPENDENCIES.md`](./DEPENDENCIES.md).

## Pemetaan Direktori Root

| Direktori Root | Status Saat Ini (2026-12-15) | Perlakuan Target PRD v3.1 | Catatan Verifikasi Fase 0 |
|---|---|---|---|
| `servers/` | Aktif (tracked) | **Tetap (Kanonik)** | 11 server MCP modular; SSOT di `config/modular-servers.json`. |
| `config/` | Aktif (tracked, `config/env/` gitignored) | **Tetap (Kanonik)** | Manifest server, `port-registry.json`, `cron-registry.json`, baseline PII/secret. |
| `shared/` | Symlink ke `core/shared` | **Tetap** | Pustaka bersama lintas server modular (`text_extractor`, `legal`, dll.). |
| `core/` | Git submodule (`mcp-core-unified`) | **Tetap (Submodule)** | Monolit `core/mcp-unified` sudah dihapus (`TASK-314`); memuat `agent_framework` & `shared`. |
| `deployments/` | Git submodule (`mcp-service-connectors`) | **Tetap (Submodule)** | Konektor deployment eksternal. |
| `apps/` | Aktif (`apps/gdrive-index/`, `apps/scheduler/`, `apps/bot/`, `apps/satria-bot/`, selesai 2026-12-16) | **Baru (Fase 4, tracked)** | Fase 4.1 (`apps/gdrive-index/`), Fase 4.2 (`apps/scheduler/`, `apps/bot/`), dan Fase 4.3 (`apps/satria-bot/`) selesai; hanya cutover systemd `:8105` (`sudo`) yang menunggu eksekusi pemilik. |
| `services/` | Aktif (tracked; `whatsapp-bot-ai/` sub-repo gitignored) | **Tetap** | Memuat `ai-orchestrator` (`:8001`, tidak dipindah), `satria-mcp` (`:8107`), `librechat`, `doctr-worker`, `colab-bridge`, `xlsx-gdrive-workflow`, serta layanan sebelum pindah ke `apps/`. |
| `archive/` | Saat ini tercantum di `.gitignore:64` | **Tracked (Fase 1)** | Wajib pencabutan aturan ignore `archive/` di `.gitignore` pada Fase 1 (`FINDING-3`), hanya untuk kode non-biner yang terbukti 0 referensi. |
| `scripts/` | Aktif (tracked) | **Tetap** | Skrip operasi, maintenance, cron, dan *wrapper* transisi GDrive index. |
| `docs/` | Aktif (tracked) | **Tetap** | Dokumentasi Tri-Tier + `docs/migration/`. |
| `tasks/` | Aktif (tracked) | **Tetap** | Gerbang siklus hidup task & `tasks_manifest.json`. |
| `public/` | Aktif (tracked) | **Tetap** | Kanal artefak publik bebas PII (`public/manifest.json`). |
| `infrastructure/` | Aktif (tracked) | **Tetap** | Unit systemd hasil generator dan konfigurasi infrastruktur. |
| `tests/` | Aktif (tracked) | **Tetap** | Suite pengujian tingkat repositori & drift-gate. |
| `workspace/` | Sebagian gitignored (`!workspace/*`) | **Data & Proyek Kerja** | `workspace/satria-bot/` sudah dipindah ke `apps/satria-bot/` (Fase 4.3, 2026-12-16); `!workspace/satria-bot/` dicabut dari `.gitignore`. |
| `storage/` | Gitignored | **Tetap (Data & Artefak)** | Isolasi data runtime, SQLite DB, laporan, dan backup (*Code is Code, Data is Storage*). |
| `logs/` | Gitignored (`!logs/.gitkeep`) | **Tetap (Log Runtime)** | Log server modular dan telemetri pemanggilan tool. |
| `skills/` | Aktif (`skills/registry/`, `16 KB`) | **Tetap (Tidak Dipindah)** | Direferensikan langsung oleh `servers/skills` (`FINDING-4`); bukan milik eksklusif Satria Bot. |
| `vendor/` | Aktif (`vendor/impeccable/`, `20 MB`) | **Ditinjau (`FINDING-2`)** | Masih aktif dipakai skill `laporan-rapat-harness` dan `frontend-design`; dikecualikan dari `archive/` Fase 1. |
| `src/` | Residu (`12 KB`, hanya `__init__.py` 0 byte) | **Kandidat Fase 1 (`archive/`)** | Dievaluasi terhadap 4 skrip ETL legacy di `scripts/` pada `DEPENDENCIES.md`. |
| `scratch/` | Gitignored (`72 KB`, 17 berkas uji) | **Pindah ke `workspace/scratch/` (Fase 1)** | Relokasi kebersihan root ke dalam ruang kerja gitignored. |
